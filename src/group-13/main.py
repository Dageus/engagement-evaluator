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
        self.config = load_app_config()
        
        self.logger = SessionLogger(self.config.logging)
        self.logger.log_event("session_init", {"dry_run": self.config.robot.dry_run})

        self.robot_client = self._connect_robot()

        self.audio_player = RobotAudioPlayer(self.robot_client) if self.robot_client else None
        self.audio_recorder = AudioCapture(self.config.audio)
        
        self.vad = VADWrapper(self.config.audio)
        self.stt = STTClient(self.config.stt)
        self.scorer = EngagementScorer(self.config.engagement_llm)
        self.responder = ResponseGenerator(self.config.response_llm)
        self.tts = TTSClient(self.config.tts)

        self.turn_counter = 0
        self.last_robot_end_time: Optional[float] = None
        self.speech_buffer = bytearray()
        self.speech_start_time: Optional[float] = None
        self.last_engagement_score: Optional[float] = None

    def _connect_robot(self) -> Optional[ElmoClient]:
        if self.config.robot.dry_run:
            print("INFO: Robot connection skipped (dry-run active).")
            return None
        try:
            client = ElmoClient(self.config.robot)
            print(f"INFO: Connected to Elmo. Status: {client.status()}")
            return client
        except Exception as e:
            print(f"ERROR: Failed to connect to robot: {e}")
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
        stt_result = self.stt.transcribe(user_pcm)

        engagement = self.scorer.score_text(
            stt_result.text, 
            previous_score=self.last_engagement_score
        )
        self.last_engagement_score = engagement.score

        response = self.responder.generate(
            stt_result.text, 
            engagement_score=engagement.score,
            action_hint=engagement.action_hint 
        )

        tts_path = None
        try:
            tts_path = self.tts.synthesize_to_tempfile(
                response.reply_text, 
                base_dir=self.logger.session_dir / "tts"
            )
        except Exception as e:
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
        self.logger.log_turn(turn_data)
        print(f"Turn {self.turn_counter} | Score: {engagement.score} | Strategy: {response.applied_action}")

        # G. Robot Actuation (Blocking)
        if tts_path:
            if self.audio_player:
                # Real Robot
                finish_time = self.audio_player.play_and_block(str(tts_path))
                self.last_robot_end_time = finish_time
            else:
                # Simulation / Dry Run
                print(f"SIMULATION: Robot says '{response.reply_text}'")
                self.last_robot_end_time = time.time()

    def run(self):
        print("System Ready. Listening...")
        speech_active = False
        last_audio_time = None

        try:
            with AudioCapture(self.config.audio) as capture:
                for frame in capture.frames():
                    now = time.time()
                    vad_event = self.vad.process(frame.data)

                    # 1. Speech Start
                    if vad_event and vad_event.kind == "start":
                        self.speech_buffer = bytearray()
                        speech_active = True
                        self.speech_start_time = vad_event.timestamp
                        last_audio_time = vad_event.timestamp

                    # 2. Speech End (Natural)
                    elif vad_event and vad_event.kind == "end" and speech_active:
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
                                self.process_turn(now, "Max Duration Limit")
                                speech_active = False
                                self.speech_buffer = bytearray()
                                continue
                            
                            # hard fallout if VAD doesn't signal speech end
                            silence_dur = now - last_audio_time
                            if silence_dur > self.config.audio.silence_timeout_seconds:
                               self.process_turn(now, "Hard Silence Timeout")

        except KeyboardInterrupt:
            print("\nSession ended by user.")
        except Exception as e:
            print("Fatal error.")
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
