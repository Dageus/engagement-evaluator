# Maintaining Engagement in Human Conversations

## SO-REAL Project Group 13

### Social Robotics and Human-Robot Interaction

## Conversation Workflow

```mermaid
flowchart LR
    A[User] -->|Prompt| B(Silero)
    B -->|Voice Activity Detection| C(Speech-to-Text)
    C -->|Filtered Text| D(Engagement Evaluation LLM)
    D -->|Score 0-100| E(Dialogue LLM)
    E -->|Generated Dialogue| F(Text-to-Speech)
    F -->|Response| A
```

## Study Variables

### Static Variables

Conversation Topic

ELMO starts the conversation with the same question/topic

### Independent Variables

ELMO's engagement tactics for conversation

### Dependent Variables

User engagement time

## Technologies Used

### VAD

[Silero VAD](https://github.com/snakers4/silero-vad)

[Cobra VAD](https://github.com/Picovoice/cobra)

[WebRTC VAD](https://github.com/wiseman/py-webrtcvad)

### STT

[Whisper](https://github.com/openai/whisper)

[Faster-Whisper](https://github.com/SYSTRAN/faster-whisper)

[RealtimeSTT](https://github.com/KoljaB/RealtimeSTT)

### LLM

[Google AI Studio - Gemini 2.0 Flash](https://aistudio.google.com/)

### TTS

[Gemini TTS](https://docs.cloud.google.com/text-to-speech/docs/gemini-tts)

[gTTS](https://github.com/pndurette/gTTS)

[coquiai/TTS](https://github.com/coqui-ai/TTS)

### Improvements

- find datasets that enable testing the LLM's capabilities in detecting verbal engagement

- (optionally) test if humor is a good engagement enhancer
