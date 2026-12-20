from utils.webvtt_export import export_to_webvtt


def test_export_to_webvtt():
    vtt = export_to_webvtt([{"start": 0.0, "end": 2.5, "text": "Tell me about yourself."}])
    assert vtt.startswith("WEBVTT")
    assert "00:00:00.000 --> 00:00:02.500" in vtt
