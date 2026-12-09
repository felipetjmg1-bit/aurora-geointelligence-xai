# Integridade de evidências e SBOM

## Inventário de componentes

O workflow `.github/workflows/supply-chain.yml` gera um inventário CycloneDX
(JSON) a partir de `requirements.txt` e publica o arquivo como artefato do
GitHub Actions. O mesmo workflow solicita uma atestação de proveniência do
SBOM pelo GitHub Actions. A atestação autentica o artefato gerado naquele
workflow; ela não certifica a segurança das dependências nem a validade
científica dos resultados.

## Manifesto de integridade de relatórios

Depois de exportar e extrair um pacote de análise, gere um manifesto SHA-256:

```bash
python scripts/evidence_integrity.py create \
  --root ./meu_pacote_aurora \
  --output ./meu_pacote_aurora.integrity.json
```

Para conferir posteriormente:

```bash
python scripts/evidence_integrity.py verify \
  --root ./meu_pacote_aurora \
  --manifest ./meu_pacote_aurora.integrity.json
```

O manifesto registra caminho relativo, tamanho e SHA-256 de cada arquivo.
A verificação detecta arquivos ausentes ou alterados e rejeita caminhos fora
da raiz. Links simbólicos não são aceitos. Mantenha o manifesto separado do
pacote para evitar que ele seja incluído no próprio hash.

**Limite importante:** SHA-256 em manifesto não é assinatura digital. Quem
puder alterar simultaneamente os arquivos e o manifesto poderá recalculá-lo.
Para comprovar autoria/origem, armazene o manifesto em local controlado e
assine-o ou gere uma atestação de proveniência em uma execução confiável.
A atestação configurada neste repositório cobre o SBOM da execução, não
qualquer relatório produzido localmente por um usuário.

O hash comprova integridade byte a byte, não exatidão temática, acurácia,
procedência do dado de satélite ou interpretação ambiental.
