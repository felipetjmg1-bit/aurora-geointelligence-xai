# Security / Segurança

## Português

O núcleo limita extensões, bytes e número de pixels e delega a decodificação a Pillow/Rasterio. Trate uploads como não confiáveis; mantenha dependências atualizadas, limite recursos de processo e use ambiente isolado.

### Bind de rede e autenticação da interface

- A aplicação agora usa `127.0.0.1` por padrão, acessível somente localmente.
- Qualquer bind fora de localhost/loopback, incluindo wildcard, IP de rede e hostname, falha de forma fechada se usuário e senha não forem configurados.
- Configure `AURORA_AUTH_USERNAME` e `AURORA_AUTH_PASSWORD` no gerenciador de segredos do ambiente. Nunca grave a senha em código, README, issue, imagem Docker, histórico Git ou log.
- Autenticação básica do Gradio não substitui TLS, proxy seguro, gestão de identidade, rate limiting, quotas por usuário, antivírus ou avaliação de segurança. Em produção, exponha somente atrás de HTTPS/TLS e controles adicionais apropriados.
- A aplicação desativa links públicos `share` do Gradio, limita a fila pendente a 8 eventos, usa concorrência padrão 2, limita threads a 4 e desativa o bypass de fila por rotas REST. Isso reduz abuso simples, mas não substitui rate limiting, quotas por usuário ou proteção contra negação de serviço.\n- Não use a interface pública para dados confidenciais, restritos ou pessoais sem avaliação jurídica/técnica, base legal, controles de acesso e política de retenção aprovados.

Segredos pertencem ao armazenamento seguro de CI/Hugging Face, nunca a código, issues, logs ou histórico Git. O token INPE_BDC_TOKEN é enviado somente ao catálogo INPE, nunca ao endpoint IBGE. As consultas STAC do INPE e Earth Search usam HTTPS, allowlists de host, validação de DNS público, redirecionamentos validados, timeout e limite de resposta. Os assets Sentinel-2 remotos são limitados a HTTPS em domínios AWS públicos validados pela camada compartilhada; o acesso COG via GDAL também deve ser restringido por política de saída de rede no ambiente de implantação. Revise proveniência e licença antes de incluir dados.

## English

The core limits file extensions, bytes and pixel count and delegates decoding to Pillow/Rasterio. Treat uploads as untrusted; keep dependencies current, constrain process resources, and use an isolated environment.

### Network binding and UI authentication

- The application now binds to `127.0.0.1` by default, so it is local-only.
- Any non-loopback bind, including wildcard, LAN/public IPs and hostnames, fails closed unless both username and password are configured.
- Set `AURORA_AUTH_USERNAME` and `AURORA_AUTH_PASSWORD` through the deployment secret manager. Never store the password in source code, README, issues, Docker images, Git history or logs.
- Gradio basic authentication does not replace TLS, a secure proxy, identity management, rate limiting, per-user quotas, antivirus or a security assessment. Production exposure must use HTTPS/TLS and appropriate additional controls.
- Gradio public share links are disabled. The queue uses a default concurrency limit of 2, disables REST-route queue bypass, caps pending work at 8 events and limits server threads to 4. This reduces simple abuse but does not replace rate limiting, per-user quotas or denial-of-service protection.\n- Do not use a public UI for confidential, restricted or personal data without approved legal/technical assessment, lawful basis, access controls and retention policy.

Secrets belong in secure CI/Hugging Face secret storage, never in code, issues, logs or Git history. Review provenance and license before adding data.
