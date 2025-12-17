from __future__ import annotations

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


class SessionController:
    """
    Orchestrates the entire HRI loop: 
    Audio -> VAD -> STT -> Engagement -> Response -> TTS -> Robot Action
    """

    def __init__(self):
        print("[SESSION] Initializing session controller...")

        # Phase 1: Config
        print("[SESSION][INIT] Loading app config...")
        self.config = load_app_config()
        print("[SESSION][INIT] App config loaded.")
        
        # Phase 2: Logger
        print("[SESSION][INIT] Initializing session logger...")
        self.logger = SessionLogger(self.config.logging)
        self.logger.log_event("session_init", {"dry_run": self.config.robot.dry_run})
        print("[SESSION][INIT] Session logger initialized.")

        # Phase 3: Robot client
        print("[SESSION][INIT] Connecting to robot client...")
        self.robot_client = self._connect_robot()
        print(f"[SESSION][INIT] Robot client ready: {bool(self.robot_client)}")

        # Phase 4: Audio I/O
        print("[SESSION][INIT] Initializing audio player/recorder...")
        self.audio_player = RobotAudioPlayer(self.robot_client) if self.robot_client else None
        self.audio_recorder = AudioCapture(self.config.audio)
        print("[SESSION][INIT] Audio player/recorder initialized.")
        
        # Phase 5: VAD
        print("[SESSION][INIT] Initializing VAD...")
        self.vad = VADWrapper(self.config.audio)
        print("[SESSION][INIT] VAD initialized.")

        # Phase 6: STT
        print("[SESSION][INIT] Initializing STT client...")
        self.stt = STTClient(self.config.stt)
        print("[SESSION][INIT] STT client initialized.")

        # Phase 7: Engagement scorer
        print("[SESSION][INIT] Initializing engagement scorer...")
        self.scorer = EngagementScorer(self.config.engagement_llm)
        print("[SESSION][INIT] Engagement scorer initialized.")

        # Phase 8: Response generator
        print("[SESSION][INIT] Initializing response generator...")
        self.responder = ResponseGenerator(self.config.response_llm)
        print("[SESSION][INIT] Response generator initialized.")

        # Phase 9: TTS
        print("[SESSION][INIT] Initializing TTS client...")
        self.tts = TTSClient(self.config.tts)
        print("[SESSION][INIT] TTS client initialized.")

        # Phase 10: Turn state
        print("[SESSION][INIT] Initializing turn/session state...")
        self.turn_counter = 0
        self.last_robot_end_time: Optional[float] = None
        self.speech_buffer = bytearray()
        self.speech_start_time: Optional[float] = None
        self.last_engagement_score: Optional[float] = None
        print("[SESSION][INIT] Turn/session state initialized.")

        print(f"[SESSION] Init complete. Dry run: {self.config.robot.dry_run}")

    def _connect_robot(self) -> Optional[ElmoClient]:
        if self.config.robot.dry_run:
            print("[SESSION] Robot connection skipped (dry-run active).")
            return None
        try:
            client = ElmoClient(self.config.robot)
            print(f"[SESSION] Connected to Elmo. Status: {client.status()}")
            return client
        except Exception as e:
            print(f"[SESSION] ERROR: Failed to connect to robot: {e}")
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
        print(f"[SESSION] Turn {self.turn_counter}: starting STT on {len(user_pcm)} bytes")
        stt_result = self.stt.transcribe(user_pcm)
        print(f"[SESSION] Turn {self.turn_counter}: STT text='{stt_result.text}' latency={stt_result.latency_ms}ms")

        engagement = self.scorer.score_text(
            stt_result.text,
            previous_score=self.last_engagement_score
        )
        self.last_engagement_score = engagement.score
        print(f"[SESSION] Turn {self.turn_counter}: engagement score={engagement.score} action_hint={engagement.action_hint}")

        response = self.responder.generate(
            stt_result.text,
            engagement_score=engagement.score,
            action_hint=engagement.action_hint
        )
        print(f"[SESSION] Turn {self.turn_counter}: response='{response.reply_text}' applied_action={response.applied_action}")
        tts_path = None
        try:
            tts_path = self.tts.synthesize_to_tempfile(
                response.reply_text, 
                base_dir=self.logger.session_dir / "tts"
            )
            print(f"[SESSION] Turn {self.turn_counter}: TTS synthesized to {tts_path}")
        except Exception as e:
            print(f"[SESSION] ERROR during TTS synthesis: {e}")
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
        print(f"[SESSION] Turn {self.turn_counter}: logging turn, termination_reason='{termination_reason}'")
        self.logger.log_turn(turn_data)
        print(f"Turn {self.turn_counter} | Score: {engagement.score} | Strategy: {response.applied_action}")

        # G. Robot Actuation (Blocking)
        if tts_path:
            if self.audio_player:
                # Real Robot
                print(f"[SESSION] Turn {self.turn_counter}: playing audio on robot")
                finish_time = self.audio_player.play_and_block(str(tts_path))
                self.last_robot_end_time = finish_time
            else:
                # Simulation / Dry Run
                print(f"SIMULATION: Robot says '{response.reply_text}'")
                self.last_robot_end_time = time.time()

    def run(self):
        print("[SESSION] System ready. Listening...")
        speech_active = False
        last_audio_time = None

        try:
            with AudioCapture(self.config.audio) as capture:
                for frame in capture.frames():
                    now = time.time()
                    vad_event = self.vad.process(frame.data)

                    # 1. Speech Start
                    if vad_event and vad_event.kind == "start":
                        print(f"[SESSION] VAD start at {vad_event.timestamp}")
                        self.speech_buffer = bytearray()
                        speech_active = True
                        self.speech_start_time = vad_event.timestamp
                        last_audio_time = vad_event.timestamp

                    # 2. Speech End (Natural)
                    elif vad_event and vad_event.kind == "end" and speech_active:
                        print(f"[SESSION] VAD end at {vad_event.timestamp}")
                        self.process_turn(vad_event.timestamp, "VAD Silence")
                        speech_active = False
                        self.speech_buffer = bytearray()

                    # 3. Recording
                    else:
                        if speech_active:
                            self.speech_buffer.extend(frame.data)
                            last_audio_time = now

                            # Safety limits
                            duration = now - (self.speech_start_time or now)
                            silence_dur = now - (last_audio_time or now)

                            if duration >= self.config.audio.max_utterance_seconds:
                                print(f"[SESSION] Max utterance duration reached ({duration:.2f}s), processing turn")
                                self.process_turn(now, "Max Duration Limit")
                                speech_active = False
                                self.speech_buffer = bytearray()
                                continue
                            
                            # hard fallout if VAD doesn't signal speech end
                            silence_dur = now - last_audio_time
                            if silence_dur > self.config.audio.silence_timeout_seconds:
                               print(f"[SESSION] Hard silence timeout ({silence_dur:.2f}s), processing turn")
                               self.process_turn(now, "Hard Silence Timeout")

        except KeyboardInterrupt:
            print("\nSession ended by user.")
        except Exception as e:
            print("[SESSION] Fatal error in main loop.")
            traceback.print_exc()
            self.logger.log_error("main_loop", e)
        finally:
            if self.robot_client:
                self.robot_client.shutdown()


def main() -> int:
    session = SessionController()
    session.run()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
