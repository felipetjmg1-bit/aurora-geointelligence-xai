# Model evaluation — Phase 2 / Avaliação de modelos — Fase 2

## Português

A Fase 2 do roadmap exige comparação documentada de pesos públicos por licença, finalidade de treinamento, sensor/bandas, custo de download e inferência em CPU antes de qualquer seleção. Critério: primeiro modelo geoespacial real que rode em CPU no MVP sem trocar o baseline — o KMeans continua como fallback honesto.

### Matriz comparativa (nov/2026)

| Modelo | Licença dos pesos | Sensor/bandas | Tamanho | Inferência em CPU | Integração | Avaliação |
|---|---|---|---|---|---|---|
| **SSL4EO-S12 ResNet18 MoCo (RGB)** — `torchgeo/resnet18_sentinel2_rgb_moco` | CC-BY-4.0 (model card) | Sentinel-2 RGB, 3 bandas | ~45 MB | Segundos | `torchvision` apenas | **Selecionado**: menor passo real — pesos de sensoriamento remoto de verdade, entrada compatível com o preview RGB, custo mínimo de dependência. |
| SSL4EO-S12 ResNet18 MoCo (13 bandas) — `torchgeo/resnet18_sentinel2_all_moco` | CC-BY-4.0 (model card) | Sentinel-2 L1C, 13 bandas | ~45 MB | Segundos | `torchvision` + adaptação de entrada | Próxima etapa natural quando o pipeline alimentar bandas brutas em vez do preview; hoje não temos calibração por banda. |
| SSL4EO-S12 ResNet18 SeCo (RGB) — `torchgeo/resnet18_sentinel2_rgb_seco` | CC-BY-4.0 (model card) | Sentinel-2 RGB | ~45 MB | Segundos | `torchvision` | Alternativa equivalente ao selecionado (contraste sazonal); MoCo escolhido por disponibilidade documentada primeiro. |
| Prithvi-EO-2.0 (NASA/IBM) | Verificar no repositório HF antes de uso | HLS, 6 bandas, 30 m | 300M/600M parâmetros (~1,2–2,4 GB) | Pesada em CPU | `terratorch`/`timm` + bandas calibradas | Forte candidato para módulos especialistas (Fase 5), excessivo para embedding de preview. |
| DOFA (foundation model dinâmico de comprimento de onda) | Verificar licença antes de uso | Multibanda configurável | ViT-B (~300+ MB) | Moderada/pesada | Dependências próprias | Reavaliar quando houver ingestão multibanda calibrada. |
| RemoteCLIP | Licença varia por checkpoint — verificar | RGB/multibanda | ~400+ MB | Moderada | `open_clip` | Interessante para busca semântica texto↔imagem (futuro), não para esta etapa. |
| SatMAE / SatMAE++ | Acadêmico — verificar | Multibanda | ViT-L (~800+ MB) | Pesada | Pesada | Fora do envelope CPU do MVP. |
| Copernicus-FM | Verificar | Multibanda | ViT (~300+ MB) | Moderada | Pesada | Idem. |

### Decisão e limites do selecionado

`resnet18_sentinel2_rgb_moco`: ResNet18 treinado por MoCo no SSL4EO-S12 (251k+ localizações globais, Sentinel-2). Pesos CC-BY-4.0 — a atribuição é registrada em cada relatório (`model_engine.license`, `source`, `publication`).

O que a engine entrega: **embedding de cena 512-d** (exportado em `embedding.json`) e **mapa médio de ativação do último bloco convolucional** reamostrado para o preview.

O que ela **não** entrega: classificação de cobertura do solo (não há cabeça treinada), refletância calibrada (as features são calculadas sobre o preview com stretch de exibição, não sobre bandas brutas), explicabilidade de modelo (o mapa de ativação não é atenção, Grad-CAM nem causalidade), e qualquer métrica de acurácia.

### Segurança do pipeline de pesos

- Download único com verificação de SHA-256 fixado no código (`WEIGHTS_REGISTRY`); arquivo com hash divergente é recusado e removido.
- Escrita atômica via arquivo `.download` + rename; cache em `AURORA_MODEL_CACHE` ou `%TEMP%/aurora-models`.
- `torch.load(..., weights_only=True)` — sem desserialização de código arbitrário.
- Torch é dependência opcional (`pip install .[model]` ou `requirements-model.txt`); sem ele o sistema cai no baseline.

## English

Phase 2 requires a documented comparison of public weights by license, training purpose, sensor/bands, download cost and CPU inference before selection. The MiniBatchKMeans baseline remains the honest fallback.

**Selected:** `resnet18_sentinel2_rgb_moco` — ResNet18 MoCo pretrained on SSL4EO-S12 (Sentinel-2 RGB), ~45 MB, CC-BY-4.0, CPU-feasible, compatible with the RGB preview. It produces a 512-d scene embedding (`embedding.json`) and a coarse activation map — **not** land-cover classification, calibrated reflectance or model explainability. Heavier candidates (Prithvi-EO-2.0, DOFA, SatMAE) are documented above for later phases that feed calibrated multiband input.

Weight pipeline security: pinned SHA-256 verification, atomic download, `weights_only=True` load, optional torch dependency with baseline fallback.
