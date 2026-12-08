# Signaturschlüssel

Hier liegt nichts Geheimes. Beim Bau leitet der GitHub-Workflow aus dem Repository-Secret
`SIGNING_SECRET` den **öffentlichen** Schlüssel ab (`cosign.pub`) und legt ihn ins Image.
Der private Schlüssel kommt nie ins Repository.
