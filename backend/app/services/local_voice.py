"""One isolated eSpeak NG synthesis. stdin is private UTF-8, stdout is raw PCM."""
import ctypes as c
import sys


def synthesize(lang, text):
    import audioop
    import espeakng_loader as loader

    if lang not in ('en','mr','hi','gu','te') or not 0 < len(text) <= 5000:
        raise ValueError('Invalid speech request')
    engine = c.CDLL(loader.get_library_path())
    # AUDIO_OUTPUT_SYNCHRONOUS, no sound device, no background thread.
    rate = engine.espeak_Initialize(2, 60, loader.get_data_path().encode(), 0x8000)
    if rate <= 0 or engine.espeak_SetVoiceByName(lang.encode('ascii')) != 0:
        raise RuntimeError('Voice unavailable')
    audio = bytearray()
    limit = rate * 2 * 120

    @c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_int, c.c_void_p)
    def collect(samples, count, events):
        if samples and count > 0:
            audio.extend(c.string_at(samples, count * 2))
        return int(len(audio) > limit)

    engine.espeak_SetSynthCallback(collect)
    engine.espeak_Synth.argtypes = [c.c_char_p,c.c_size_t,c.c_uint,c.c_int,c.c_uint,
                                     c.c_uint,c.c_void_p,c.c_void_p]
    # UTF-8 only, with SSML disabled for citizen-provided content.
    if engine.espeak_Synth(text, len(text)+1, 0, 1, 0, 1, None, None) or not audio or len(audio)>limit:
        raise RuntimeError('Speech synthesis failed')
    return audioop.ratecv(audio, 2, 1, rate, 8000, None, 1, 1)[0]


if __name__ == '__main__':
    sys.stdout.buffer.write(synthesize(sys.argv[1], sys.stdin.buffer.read(5001)))
