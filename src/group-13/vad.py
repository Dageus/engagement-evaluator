from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Optional

import torch
from config import AudioConfig
from silero_vad import load_silero_vad

logger = logging.getLogger(__name__)


@dataclass
class SpeechEvent:
    kind: str
    timestamp: float


class VADWrapper:
    """
    Wrap Silero VAD for streaming inference.
    Maintains internal state to detect speech start/end with hysteresis.
    """

    def __init__(self, config: AudioConfig):
        self.config = config
        # Load model with force_reload=False to speed up startups
        self.model = load_silero_vad()
        self._in_speech = False
        
        self.threshold = 0.5
        
        # 32ms frames. 20 frames ≈ 640ms of silence required to stop.
        self.min_silence_frames = 20 
        self.silence_counter = 0

    def process(self, pcm16: bytes) -> Optional[SpeechEvent]:
        """
        Process a single chunk of audio (ideally 32ms/512 samples at 16k).
        Returns a SpeechEvent if state changes, otherwise None.
        """
        if not self.model:
            return None

        # 1. Prepare Tensor (Normalize int16 to float32)
        # Note: Silero is very specific about input dimensions.
        tensor = torch.frombuffer(bytearray(pcm16), dtype=torch.int16).float() / 32768.0
        
        # Add batch dimension: (N) -> (1, N)
        if tensor.dim() == 1:
            tensor = tensor.unsqueeze(0)

        # 2. Inference (Streaming)
        # The model internally handles state if you feed it sequentially
        # output is a single float probability (0.0 to 1.0)
        with torch.no_grad():
            speech_prob = self.model(tensor, self.config.sample_rate).item()

        now = time.time()

        if speech_prob >= self.threshold:
            # SPEECH DETECTED
            self.silence_counter = 0 # Reset silence counter
            
            if not self._in_speech:
                self._in_speech = True
                return SpeechEvent(kind="start", timestamp=now)
        
        else:
            # SILENCE DETECTED
            if self._in_speech:
                # Don't stop immediately! Count the frames of silence.
                self.silence_counter += 1
                
                # Only trigger END if we have seen enough consecutive silence frames
                if self.silence_counter >= self.min_silence_frames:
                    self._in_speech = False
                    self.silence_counter = 0
                    return SpeechEvent(kind="end", timestamp=now)
        
        # 3. State Machine with Hysteresis
        # CASE A: Silence -> Speech
        # if not self._in_speech and speech_prob >= self.threshold_start:
        #     self._in_speech = True
        #     logger.debug(f"VAD: Speech START (prob {speech_prob:.2f})")
        #     return SpeechEvent(kind="start", timestamp=now)
        #
        # # CASE B: Speech -> Silence
        # # We use a lower threshold to exit, so we don't cut off quiet endings
        # elif self._in_speech and speech_prob < self.threshold_end:
        #     self._in_speech = False
        #     logger.debug(f"VAD: Speech END (prob {speech_prob:.2f})")
        #     return SpeechEvent(kind="end", timestamp=now)

        return None

    def reset(self):
        """Reset the model states (useful between sessions)."""
        if self.model:
            self.model.reset_states()
        self._in_speech = False
        self.silence_counter = 0


if __name__ == "__main__":
    import sounddevice as sd
    import sys
    
    # 1. Setup
    print("--- Initializing VAD for Microphone Test ---")
    config = AudioConfig(sample_rate=16000, frame_ms=32)
    vad = VADWrapper(config)
    
    # Calculate exact block size (512 samples for 32ms at 16kHz)
    block_size = int(config.sample_rate * config.frame_ms / 1000)

    print(f"Opening Microphone (Device Default)... {block_size} samples per chunk")
    print("Speak into your mic. Press Ctrl+C to stop.")
    print("\nVisualizer: [ _ = Silence ]  [ # = Speech ]")
    print("-" * 60)

    try:
        # 2. Open Stream
        # dtype='int16' is CRITICAL because vad.process expects raw PCM16 bytes
        with sd.InputStream(samplerate=config.sample_rate, 
                            channels=1, 
                            dtype='int16', 
                            blocksize=block_size) as stream:
            while True:
                # 3. Read Audio
                # stream.read returns (data, overflow_flag)
                data, overflow = stream.read(block_size)
                
                if overflow:
                    print("!", end="", flush=True) # Warning for buffer overflow

                # 4. Process
                # data is a numpy array of int16; convert to raw bytes
                pcm_bytes = data.tobytes()
                event = vad.process(pcm_bytes)

                # 5. Visualize
                state_char = "#" if vad._in_speech else "_"
                
                # Make it look like a scanner bar
                sys.stdout.write(state_char)
                sys.stdout.flush()
                
                # Optional: Newline on event for readability
                if event:
                    if event.kind == "start":
                        sys.stdout.write(" [START] ")
                    elif event.kind == "end":
                        sys.stdout.write(" [END] ")

    except KeyboardInterrupt:
        print("\n\nTest Stopped.")
    except Exception as e:
        print(f"\n\nERROR: {e}")
        print("Ensure 'sounddevice' is installed and your mic is active.")
