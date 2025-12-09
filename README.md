# Maintaining Engagement in Human Conversations

## SO-REAL Project Group 13 - Social Robotics and Human-Robot Interaction

## Conversation Workflow

```mermaid
flowchart LR
    A[User] -->|Speech Utterance| B(VAD & Audio Buffer)
    B -->|Speech Audio Chunk| C(Faster-Whisper ASR)
    C -->|Transcribed Text| D(Engagement Scoring LLM)
    D -->|Engagement Score 0-100| E(Dialogue Generation LLM)
    E -->|Generated Response Text| F(Text-to-Speech Model)
    F -->|Generated Audio Response| A
```

## Real-time Processing

```mermaid
stateDiagram
    direction TB
    [*] --> SileroVAD: ~30ms audio segments
    state vad_choice <<choice>>
    SileroVAD --> vad_choice: Detected speech?
    vad_choice --> SileroVAD: No
    vad_choice --> FasterWhisper: Yes
    FasterWhisper -->EngagementLLM: Transcribed Text
    EngagementLLM -->ResponseLLM:Score 0-100 + Text
    ResponseLLM --> [*] : Generated Response
```

## Study Variables

### Static Variables

Conversation Topic

ELMO starts the conversation with the same question/topic

### Independent Variables

ELMO's engagement tactics for conversation

### Dependent Variables

User engagement time

## Development

The source code for the project is located inside the [SRProject](https://gitlab.rnl.tecnico.ulisboa.pt/srhri/group-13/-/tree/main/SRProject) directory.

### Requirements

- [`just`](https://github.com/casey/just) (optional)

- [`poetry`](https://python-poetry.org/)

### Building / Running

To install the dependencies locally run:

```bash
poetry install
```

To run the project:

```bash
poetry run python src/group-13/main.py
```

## Technologies Used

### VAD

- [Silero VAD](https://github.com/snakers4/silero-vad)

- [Cobra VAD](https://github.com/Picovoice/cobra)

- [WebRTC VAD](https://github.com/wiseman/py-webrtcvad)

### STT

- [Whisper](https://github.com/openai/whisper)

- [Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)

- [RealtimeSTT](https://github.com/KoljaB/RealtimeSTT)

### VAD + STT

- [SimulStreaming](https://github.com/ufal/SimulStreaming)

- [WhisperLive](https://github.com/collabora/WhisperLive)

### LLM

- [Google AI Studio - Gemini 2.0 Flash](https://aistudio.google.com/)

### TTS

- [Gemini TTS](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)

- [gTTS](https://github.com/pndurette/gTTS)

- [coquiai/TTS](https://github.com/coqui-ai/TTS)

### Improvements

- find datasets that enable testing the LLM's capabilities in detecting verbal engagement

- (optionally) test if humor is a good engagement enhancer
