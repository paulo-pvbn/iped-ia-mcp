

def test_escape_field_colons():
    from iped_mcp.lucene import escape_field_colons as e

    assert e("audio:transcription:*") == "audio\\:transcription:*"
    assert e("ufed:a:b AND nome:joao") == "ufed\\:a:b AND nome:joao"
    assert e('"a:b:c" OR audio:transcription:ola') == '"a:b:c" OR audio\\:transcription:ola'
    assert e("audio\\:transcription:x") == "audio\\:transcription:x"
