# Extraction limitations

- The original TGZ and original ARK reports contain restricted credential and licensing material and are kept outside Git. The versioned sources are synthetic redaction derivatives.
- 27 TGZ source files were excluded and 36 files were redacted. ARK embedded credential, certificate and license values were redacted in separate derived HTML/JSON files. See the redaction manifests.
- Redacted values are represented by `[REDACTED]` in source derivatives. The document uses `[VALOR OMITIDO POR SEGURANÇA]` where a secure omission is exposed in document text.
- The collector reported 256 kubectl error-log lines. This does not prove complete collection coverage.
- Microsoft Word native review is unavailable. LibreOffice conversion and XML checks do not establish native Word acceptance.
