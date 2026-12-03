import codecs


def decode_manifest(raw):
    if raw.startswith(codecs.BOM_UTF32_LE):
        return raw[4:].decode("utf-32-le"), "utf-32-le-bom"

    if raw.startswith(codecs.BOM_UTF32_BE):
        return raw[4:].decode("utf-32-be"), "utf-32-be-bom"

    if raw.startswith(codecs.BOM_UTF16_LE):
        return raw[2:].decode("utf-16-le"), "utf-16-le-bom"

    if raw.startswith(codecs.BOM_UTF16_BE):
        return raw[2:].decode("utf-16-be"), "utf-16-be-bom"

    if raw.startswith(codecs.BOM_UTF8):
        return raw.decode("utf-8-sig"), "utf-8-sig"

    return raw.decode("utf-8"), "utf-8"


def encode_manifest(content, encoding):
    formats = {
        "utf-16-le-bom": (codecs.BOM_UTF16_LE, "utf-16-le"),
        "utf-16-be-bom": (codecs.BOM_UTF16_BE, "utf-16-be"),
        "utf-32-le-bom": (codecs.BOM_UTF32_LE, "utf-32-le"),
        "utf-32-be-bom": (codecs.BOM_UTF32_BE, "utf-32-be"),
    }

    if encoding in formats:
        bom, codec = formats[encoding]
        return bom + content.encode(codec)

    return content.encode(encoding)
