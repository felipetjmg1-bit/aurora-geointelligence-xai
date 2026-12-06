# Reprodutibilidade de ambiente

O projeto suporta Python 3.11 e mantém o fluxo principal CPU-first. O arquivo requirements.txt define intervalos compatíveis; não é um lockfile exato.

## Gerar requirements.lock dentro do Docker

O workflow [resolve-lockfile.yml](../.github/workflows/resolve-lockfile.yml) executa a resolução em Python 3.11, instala o resultado com `--require-hashes`, executa `pip check` e publica `requirements.lock` como artefato do GitHub Actions. O artefato é temporário (14 dias); após revisão, o arquivo deve ser adicionado ao repositório para que o Dockerfile passe a usá-lo.

Na raiz do repositório:

```bash
docker run --rm -v "$PWD:/workspace" -w /workspace python:3.11-slim sh -lc "python -m pip install --no-cache-dir pip==26.3 pip-tools==7.7.0 && pip-compile --resolver=backtracking --generate-hashes --output-file=requirements.lock requirements.txt"
```

O comando resolve as dependências no Python 3.11 do container e grava requirements.lock no diretório do projeto. Revise e versione o arquivo junto com requirements.txt.

## Instalar o ambiente travado

Depois de gerar e versionar requirements.lock:

```bash
python -m pip install --require-hashes -r requirements.lock
```

Para validar dentro do container:

```bash
docker run --rm -v "$PWD:/workspace" -w /workspace python:3.11-slim sh -lc "python -m pip install --no-cache-dir --require-hashes -r requirements.lock"
```

Alternativamente, pip freeze captura o ambiente já instalado, mas não gera hashes nem resolve dependências declarativamente:

```bash
docker run --rm -v "$PWD:/workspace" -w /workspace python:3.11-slim sh -lc "python -m pip install -r requirements.txt && python -m pip freeze > requirements.lock"
```

Nesse segundo formato, instale requirements.lock sem --require-hashes. Não misture os dois formatos.

## Verificação

```bash
python --version
python -m pip check
pytest -q
```

Só considere o lockfile validado depois de executar pip check e a suíte de testes no mesmo ambiente que será publicado. Lockfile não é evidência de validação científica.

## Controles de privacidade e temporários

- AURORA_MAX_UPLOAD_MB define o limite de tamanho dos arquivos (padrão: 100 MB; permitido: 1 a 4096 MB).
- AURORA_REDACT_REPORT_METADATA=1 ativa a redação de campos identificadores, como nomes de arquivo, endereços de contato e URLs de assets, nos relatórios criados pela camada de serviços.
- AURORA_STAC_ALLOWED_HOSTS permite configurar hosts HTTPS autorizados, separados por vírgula. O padrão contempla o catálogo Earth Search e endpoints AWS usados para os assets públicos.
- Arquivos temporários Aurora antigos são removidos na próxima chamada de serviço, com retenção padrão de 24 horas. Eles não são apagados imediatamente porque a interface Gradio precisa disponibilizar os arquivos de saída para download.

Esses controles são medidas técnicas auxiliares. Não implementam autenticação, autorização multiusuário, política de retenção institucional, avaliação de impacto ou conformidade LGPD por si sós.
