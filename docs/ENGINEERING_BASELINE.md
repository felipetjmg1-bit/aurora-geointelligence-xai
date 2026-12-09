# Baseline de engenharia: Aurora GeoIntelligence XAI

> Estado registrado a partir da documentação pública do projeto. Não equivale a auditoria independente, certificação ou aprovação de implantação.

## Identificação e maturidade
- **Projeto:** Aurora GeoIntelligence XAI
- **Maturidade observada:** Aplicação CPU-first com pipeline geoespacial
- **Responsável:** Impulso Digital Soluções em IA
- **Repositório:** https://github.com/felipetjmg1-bit/aurora-geointelligence-xai

## Escopo verificável
Fluxo de inspeção raster/GeoTIFF, janelas, índices espectrais opcionais, análise temporal e relatórios rastreáveis; evidências para revisão humana, não decisão ambiental autônoma.

## Arquitetura observável
Python 3.11; NumPy; Rasterio/GDAL; scikit-learn; Gradio; CPU-first.

## Instalação e reprodução
Siga o [README](../README.md), os manifestos e as versões fixadas. Registre sistema operacional, runtime, comandos e resultados para cada execução reproduzível.

## Plano mínimo de validação
Executar workflow CI; pytest; validar CRS, nodata, janelas, rasters grandes, memória, alinhamento espacial e datasets de referência; registrar benchmarks reproduzíveis.

## Segurança, privacidade e limites
Validar origem/licença de imagens; documentar incerteza; não apresentar classificação como diagnóstico ambiental sem validação independente.

## Critérios para release
- [ ] Instalação limpa reproduzível.
- [ ] Testes e verificações de qualidade executados com logs.
- [ ] Dependências e versões fixadas/revisadas.
- [ ] Limites e riscos documentados.
- [ ] Changelog, versão e instruções de rollback publicados.
- [ ] Evidências sem segredos ou dados sensíveis.

## Manutenção
Atualizar após qualquer mudança de arquitetura ou comportamento. Separar explicitamente o que foi planejado, implementado, testado e validado externamente.
