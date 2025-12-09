"""
The workflow should be:
    - constant loop reading ~30ms of audio to run the VAD
    - once the VAD flags speech, start bufferinf the speech
    - when the VAD signals the end of speech, pass the buffer to whisper
    - faster-whisper runs STT
    - the transcribed text should be sent to the LLM API after the system prompt has been prepared
"""
