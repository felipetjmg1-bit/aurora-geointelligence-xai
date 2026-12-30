# Instalação e distribuição

## Requisitos

- Python 3.10 ou 3.11
- Dependências nativas compatíveis com Rasterio/GDAL na plataforma escolhida
- Ambiente virtual recomendado

## Instalação a partir do repositório

```bash
git clone https://github.com/felipetjmg1-bit/aurora-geointelligence-xai.git
cd aurora-geointelligence-xai
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

Para desenvolvimento e testes:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

## Inicialização local

```bash
aurora-geointelligence
```

O comando abre a interface Gradio em `127.0.0.1` por padrão, somente local. Também permanece disponível `python app.py` na raiz do clone. A variável `PORT` controla a porta (padrão 7860), e `AURORA_SERVER_NAME` controla o endereço de bind.

**Exposição pública:** qualquer bind fora de localhost/loopback exige `AURORA_AUTH_USERNAME` e `AURORA_AUTH_PASSWORD`, fornecidos por um gerenciador de segredos. Use HTTPS/TLS e controles adicionais; autenticação básica não é, isoladamente, uma implantação de produção.

## Construir e verificar a distribuição

```bash
python -m pip install build
python -m build
python -m pip install --force-reinstall --no-deps dist/aurora_geointelligence_xai-0.2.0-py3-none-any.whl
python -c "import aurora_geointelligence; print(aurora_geointelligence.__version__)"
```

O arquivo wheel contém o pacote Python e o módulo da interface. O Docker continua sendo uma alternativa de execução reproduzível. A construção local de um wheel não substitui a execução da CI nem a validação científica.

## Perfil de dependências

As dependências obrigatórias são CPU-first e não incluem PyTorch, TensorFlow ou Transformers. A instalação `.[dev]` adiciona ferramentas de qualidade e testes. Não há extra de foundation model nesta versão: modelos externos só devem ser adicionados após revisão formal de código, licença, checkpoint, hash, sensores, bandas, RAM e benchmark em CPU.
