from __future__ import annotations

import logging
import sys
import traceback
import time
from typing import Optional

from audio import AudioCapture
from config import load_app_config
from elmo_client import ElmoClient
from engagement import EngagementScorer
from playback import RobotAudioPlayer
from response import ResponseGenerator
from session_logger import SessionLogger, SessionTurn
from stt import STTClient
from tts import TTSClient
from vad import VADWrapper
from local_audio_player import LocalAudioPlayer

# 1. Create the logger for this file
logger = logging.getLogger(__name__)


class SessionController:
    """
    Orchestrates the entire HRI loop: 
    Audio -> VAD -> STT -> Engagement -> Response -> TTS -> Robot Action
    """

    def __init__(self):
        logger.info("Initializing session controller...")

        # Phase 1: Config
        logger.info("Loading app config...")
        self.config = load_app_config()

        if self.config.robot.ip is None:
            logger.warning("No Robot IP detected. Forcing DRY_RUN mode.")
            self.config.robot.dry_run = True

        logger.info("App config loaded.")
        
        # Phase 2: Logger
        logger.info("Initializing session logger...")
        self.logger = SessionLogger(self.config.logging)
        self.logger.log_event("session_init", {"dry_run": self.config.robot.dry_run})
        logger.info("Session logger initialized.")

        # Phase 3: Robot client
        logger.info("Connecting to robot client...")
        self.robot_client = self._connect_robot()
        logger.info(f"Robot client ready: {bool(self.robot_client)}")

        # Phase 4: Audio I/O
        logger.info("Initializing audio player/recorder...")

        if self.robot_client:
            self.audio_player = RobotAudioPlayer(self.robot_client)
            logger.info("Using REAL Robot Audio Player.")
        else:
            self.audio_player = LocalAudioPlayer()
            logger.info("Using LOCAL Audio Player (Simulation).")

        self.audio_recorder = AudioCapture(self.config.audio)
        logger.info("Audio player/recorder initialized.")
        
        # Phase 5: VAD
        logger.info("Initializing VAD...")
        self.vad = VADWrapper(self.config.audio)
        logger.info("VAD initialized.")

        # Phase 6: STT
        logger.info("Initializing STT client...")
        self.stt = STTClient(self.config.stt)
        logger.info("STT client initialized.")

        # Phase 7: Engagement scorer
        logger.info("Initializing engagement scorer...")
        self.scorer = EngagementScorer(self.config.engagement_llm)
        logger.info("Engagement scorer initialized.")

        # Phase 8: Response generator
        logger.info("Initializing response generator...")
        self.responder = ResponseGenerator(self.config.response_llm)
        logger.info("Response generator initialized.")

        # Phase 9: TTS
        logger.info("Initializing TTS client...")
        self.tts = TTSClient(self.config.tts)
        logger.info("TTS client initialized.")

        # Phase 10: Turn state
        logger.info("Initializing turn/session state...")
        self.turn_counter = 0
        self.last_robot_end_time: Optional[float] = None
        self.speech_buffer = bytearray()
        self.speech_start_time: Optional[float] = None
        self.last_engagement_score: Optional[float] = None
        logger.info("Turn/session state initialized.")

        logger.info(f"Init complete. Dry run: {self.config.robot.dry_run}")

    def _connect_robot(self) -> Optional[ElmoClient]:
        if self.config.robot.dry_run:
            logger.info("Robot connection skipped (dry-run active).")
            return None
        try:
            client = ElmoClient(self.config.robot)
            logger.info(f"Connected to Elmo. Status: {client.status()}")
            return client
        except Exception as e:
            logger.error(f"Failed to connect to robot: {e}")
            self.logger.log_error("robot_connect", e)
            return None

    def process_turn(self, end_timestamp: float, termination_reason: str):
        """
        Core pipeline logic. Triggered when VAD detects end of speech.
        """
        system_start_time = time.time()
        self.turn_counter += 1

        user_latency = None
        if self.turn_counter > 1 and self.speech_start_time and self.last_robot_end_time:
            user_latency = self.speech_start_time - self.last_robot_end_time

        user_pcm = bytes(self.speech_buffer)
        logger.info(f"Turn {self.turn_counter}: starting STT on {len(user_pcm)} bytes")
        stt_result = self.stt.transcribe(user_pcm)
        logger.info(f"Turn {self.turn_counter}: STT text='{stt_result.text}' latency={stt_result.latency_ms}ms")

        engagement = self.scorer.score_text(
            stt_result.text,
            previous_score=self.last_engagement_score
        )
        self.last_engagement_score = engagement.score
        logger.info(f"Turn {self.turn_counter}: engagement score={engagement.score} action_hint={engagement.action_hint}")

        response = self.responder.generate(
            stt_result.text,
            engagement_score=engagement.score,
            action_hint=engagement.action_hint
        )
        logger.info(f"Turn {self.turn_counter}: response='{response.reply_text}' applied_action={response.applied_action}")
        tts_path = None
        try:
            tts_path = self.tts.synthesize_to_tempfile(
                response.reply_text, 
                base_dir=self.logger.session_dir / "tts"
            )
            logger.info(f"Turn {self.turn_counter}: TTS synthesized to {tts_path}")
        except Exception as e:
            logger.error(f"ERROR during TTS synthesis: {e}")
            self.logger.log_error("tts_synthesis", e)

        processing_latency = (time.time() - system_start_time) * 1000
        turn_data = SessionTurn(
            turn_id=self.turn_counter,
            timestamp=time.time(),
            user_text=stt_result.text,
            user_audio_duration=end_timestamp - (self.speech_start_time or 0),

            user_response_latency=user_latency,
            processing_latency_ms=processing_latency,
            stt_latency_ms=stt_result.latency_ms,

            engagement_score=engagement.score,
            engagement_rationale=engagement.rationale,

            suggested_strategy=engagement.action_hint,
            applied_strategy=response.applied_action,

            reply_text=response.reply_text,
            tts_path=str(tts_path) if tts_path else None,
            notes=termination_reason
        )
        logger.info(f"Turn {self.turn_counter}: logging turn, termination_reason='{termination_reason}'")
        self.logger.log_turn(turn_data)
        logger.info(f"Turn {self.turn_counter} | Score: {engagement.score} | Strategy: {response.applied_action}")

        # G. Robot Actuation (Blocking)
        if tts_path:
            if self.audio_player:
                # Real Robot or Local Audio
                logger.info(f"Turn {self.turn_counter}: playing audio...")
                finish_time = self.audio_player.play_and_block(str(tts_path))
                self.last_robot_end_time = finish_time
            else:
                # Fallback Simulation
                logger.info(f"SIMULATION: Robot says '{response.reply_text}'")
                self.last_robot_end_time = time.time()

    def run(self):
        speech_active = False
        last_audio_time = None

        try:
            if self.robot_client:
                self.robot_client.play_sound("start.wav")
                time.sleep(4)
            logger.info("System ready. Listening...")
            with AudioCapture(self.config.audio) as capture:
                for frame in capture.frames():
                    now = time.time()
                    vad_event = self.vad.process(frame.data)

                    # 1. Speech Start
                    if vad_event and vad_event.kind == "start":
                        # Using print with flush for real-time visual feedback, logger for record
                        sys.stdout.write(f"\r[SESSION] >> SPEECH DETECTED at {vad_event.timestamp:.2f}")
                        sys.stdout.flush()
                        
                        self.speech_buffer = bytearray()
                        speech_active = True
                        self.speech_start_time = vad_event.timestamp
                        last_audio_time = vad_event.timestamp

                    # 2. Speech End (Natural)
                    elif vad_event and vad_event.kind == "end" and speech_active:
                        print("") # New line after the carriage return print above
                        logger.info(f"SPEECH ENDED at {vad_event.timestamp:.2f}")
                        
                        # A. Process the turn (Blocking)
                        self.process_turn(vad_event.timestamp, "VAD Silence")
                        
                        # B. Reset State
                        speech_active = False
                        self.speech_buffer = bytearray()
                        
                        # C. Flush audio captured while robot was speaking
                        # logger.info("Flushing audio buffer (removing ghost audio)...")
                        # capture.clear()
                        
                        # D. Reset VAD to prevent immediate re-trigger
                        self.vad.reset()

                    # 3. Recording
                    else:
                        if speech_active:
                            self.speech_buffer.extend(frame.data)
                            last_audio_time = now

                            # Safety limits
                            duration = now - (self.speech_start_time or now)
                            silence_dur = now - (last_audio_time or now)

                            if duration >= self.config.audio.max_utterance_seconds:
                                logger.warning(f"Max utterance duration reached ({duration:.2f}s), processing turn")
                                self.process_turn(now, "Max Duration Limit")
                                speech_active = False
                                self.speech_buffer = bytearray()
                                continue
                            
                            if silence_dur > self.config.audio.silence_timeout_seconds:
                                logger.warning(f"Hard silence timeout ({silence_dur:.2f}s), processing turn")
                                self.process_turn(now, "Hard Silence Timeout")
                                speech_active = False
                                self.speech_buffer = bytearray()
                                capture.clear()
                                self.vad.reset()

        except Exception as e:
            logger.critical("Fatal error in main loop.")
            traceback.print_exc()
            self.logger.log_error("main_loop", e)
        # finally:
            # if self.robot_client:
            #     self.robot_client.shutdown()


def main() -> int:
    # 2. Configure Logging 
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S"
    )

    # 3. Handle Ctrl+C globally
    try:
        session = SessionController()
        session.run()
        return 0
    except KeyboardInterrupt:
        print("\n")
        logger.info("Session ended by user (Ctrl+C). Exiting...")
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
