# Execução reproduzível com Docker

O container usa Python 3.11, execução CPU-first e as dependências declaradas em `requirements.txt`. O Rasterio é instalado por wheel quando disponível, reduzindo a necessidade de compilar GDAL no container.

## Construir

```bash
docker build -t aurora-geointelligence-xai .
```

## Executar com autenticação

O container faz bind em `0.0.0.0` para aceitar conexões encaminhadas pelo Docker. A inicialização agora falha se as credenciais não forem fornecidas.

Configure usuário e senha fora do histórico do terminal, usando um gerenciador de segredos ou variáveis já exportadas no ambiente:

```bash
export AURORA_AUTH_USERNAME="operador"
# Defina AURORA_AUTH_PASSWORD por um gerenciador de segredos.
docker run --rm -p 7860:7860 \
  -e AURORA_AUTH_USERNAME \
  -e AURORA_AUTH_PASSWORD \
  aurora-geointelligence-xai
```

Abra `http://localhost:7860`. Em produção, use HTTPS/TLS atrás de um proxy seguro. A autenticação básica do Gradio não substitui gestão de identidade, rate limiting, quotas, antivírus ou avaliação de segurança.

## Dados persistentes

O container não copia cenas de satélite para a imagem. Monte um diretório de entrada/saída apenas quando uma rotina ou integração do projeto oferecer suporte explícito a esses caminhos:

```bash
docker run --rm -p 7860:7860 \
  -e AURORA_AUTH_USERNAME \
  -e AURORA_AUTH_PASSWORD \
  -v "$PWD/data:/data:ro" \
  aurora-geointelligence-xai
```

## Reprodutibilidade e limites

- A imagem fixa a família do Python em 3.11, mas as dependências ainda usam faixas de versão em `requirements.txt`; isso não equivale a um lockfile binário totalmente reproduzível.
- Para reproduções científicas, registre a versão da imagem, o digest, o commit do código, as versões efetivamente instaladas e os metadados dos dados.
- O limite padrão de upload é de 100 MB e pode ser configurado com a variável `AURORA_MAX_UPLOAD_MB`. O valor maior só deve ser usado quando o servidor, disco temporário, proxy e memória disponível suportarem o fluxo.
- O container não inclui pesos de modelos fundamentais nem baixa modelos automaticamente.
- Use apenas dados com licença e autorização compatíveis com o uso pretendido.
