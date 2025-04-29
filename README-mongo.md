if you get ssl error try to fix it with running:

```bash
export SSL_CERT_FILE=$(python -c "import certifi; print(certifi.where())")
```