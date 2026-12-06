# Reprodutibilidade de ambiente

O projeto suporta Python 3.11 e mantém o fluxo principal CPU-first. O arquivo requirements.txt define intervalos compatíveis; não é um lockfile exato.

## Gerar requirements.lock dentro do Docker

Na raiz do repositório:

```bash
docker run --rm -v "$PWD:/workspace" -w /workspace python:3.11-slim sh -lc "python -m pip install --no-cache-dir --upgrade pip pip-tools && pip-compile --resolver=backtracking --generate-hashes --output-file=requirements.lock requirements.txt"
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
