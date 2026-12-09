# QA review and corrections — 16 Nov 2026 / Revisão de QA e correções

## Português

Revisão sênior do MVP v0.1.0 com testes executados localmente (Python 3.13). 13 testes passando após as correções.

### Correções aplicadas

| Severidade | Problema | Correção |
|---|---|---|
| **Alta** | Fluxo padrão da UI quebrado: o dropdown enviava `"Nenhum"` (string truthy) para `run_analysis`, que chamava `spectral_index("NENHUM")` e falhava com "Índice não reconhecido". Toda análise com o valor padrão do dropdown retornava erro. | `app.py` agora só repassa `NDVI`/`NDWI`; `run_analysis` normaliza `"Nenhum"`/`"None"`/`""` para `None` (defesa em profundidade). Teste de regressão adicionado. |
| **Média** | Exaustão de memória via TIFF multibanda: o limite verificava `largura × altura` mas não o número de bandas. Um arquivo de <100 MB com milhares de bandas poderia alocar dezenas de GB em `float32`. | Novo limite `MAX_RASTER_ELEMENTS` (200M elementos ≈ 800 MB float32), verificado antes do `dataset.read()` e após qualquer carregamento. Teste de regressão adicionado. |
| **Baixa** | Vazamento de arquivos temporários: cada análise criava `aurora-analysis-*.zip` em `%TEMP%` sem limpeza. | `_cleanup_stale_archives()` remove archives com mais de 1 hora a cada execução. |
| **Baixa** | `.github/FUNDING.ym` com erro de digitação (template GitHub Funding não reconhecido). | Renomeado para `FUNDING.yml`. Conteúdo ainda é o template vazio — preencher quando houver conta de patrocínio. |
| **Baixa** | `matplotlib` em `requirements.txt` sem uso no código. | Removido. |
| **Baixa** | Pacote não instalável: sem `__init__.py` nem `pyproject.toml`; import por hack de `sys.path`. | Adicionados `src/aurora_geointelligence/__init__.py` e `pyproject.toml` (setuptools, layout `src/`). `pip install -e .` agora funciona. |
| **Melhoria** | CI documentado mas inativo. | Workflow ativado em `.github/workflows/tests.yml`; README e ROADMAP atualizados. |

### Observações mantidas (não corrigidas, por decisão de escopo)

- `run_analysis` aloca o raster inteiro em memória (`float32`). Para cenas reais de satélite (100k km²), será necessário processamento em blocos/janelas (`rasterio.windows`) — pré-requisito para a Fase 2.
- O stretch percentil 2–98 é por banda e por cena; comparação entre cenas exige normalização consistente (relevante para Fase 4, análise temporal).
- Metadados EXIF/tags são registrados no relatório — manter o aviso de revisão antes de compartilhar (já documentado em `DATA_GOVERNANCE.md`).
- `app.py` sobe em `0.0.0.0` sem autenticação — aceitável para demo local/HF Space, mas não expor diretamente em rede institucional sem camada de auth.

### Resultado da suíte

```
15 passed, 2 warnings (rasterio NotGeoreferencedWarning em fixtures sintéticas)
```

### Fase 2 — engine opcional de embeddings (mesma revisão)

Implementada conforme o roadmap: avaliação documentada em [`MODEL_EVALUATION.md`](MODEL_EVALUATION.md), seleção do `resnet18_sentinel2_rgb_moco` (ResNet18 MoCo, SSL4EO-S12, CC-BY-4.0, ~45 MB), baseline KMeans preservado como padrão e fallback.

| Item | Verificação |
|---|---|
| Engine real | `from_registry()` baixa os pesos (8,6 s na 1ª vez, 3,9 s com cache), produz embedding 512-d e mapa de ativação no tamanho do preview. Verificado com pesos reais em CPU. |
| Compatibilidade do checkpoint | `load_state_dict` limpo — somente `fc.*` ausente (esperado; a cabeça é substituída por `Identity`), zero chaves inesperadas. |
| Segurança do pipeline de pesos | SHA-256 fixado (`e3a335…1ac8`), download atômico, `torch.load(weights_only=True)`, hash e carga sobre o mesmo buffer (sem re-leitura — elimina TOCTOU). |
| Fallback | Sem torch ou sem engine selecionada, o fluxo do baseline é idêntico ao anterior (teste de regressão cobre `model_engine is None`). |
| Pré-processamento | Resize mantendo aspecto (lado menor = 256) + center crop 224, alinhado ao transform documentado dos pesos. |
| Supply chain | Scanner de IoCs do ECC executado no repositório — limpo. |

### Ressalvas da Fase 2

- Features do backbone são calculadas sobre o preview com stretch — não sobre bandas brutas calibradas (documentado em `LIMITATIONS.md` e no relatório JSON).
- O mapa de ativação é visualização de features genéricas, não explicação de decisão.
- Cache de pesos em diretório temporário compartilhado; `AURORA_MODEL_CACHE` permite fixar um diretório dedicado em ambientes multiusuário.

## English

Senior review of MVP v0.1.0 with tests executed locally (Python 3.13). 13 tests passing after fixes.

### Applied fixes

- **High:** default UI flow was broken — the `"Nenhum"` dropdown value crashed every default analysis. Fixed at the boundary (`app.py`) and in the core (`run_analysis` normalization); regression test added.
- **Medium:** memory exhaustion via many-band TIFFs — band count was unchecked. Added `MAX_RASTER_ELEMENTS` guard before `dataset.read()` and after any load; regression test added.
- **Low:** temp archive leak (`aurora-analysis-*.zip`) — hourly-stale files now cleaned per run.
- **Low:** `FUNDING.ym` typo renamed to `FUNDING.yml`; unused `matplotlib` dependency removed; proper `pyproject.toml` + `__init__.py` packaging; CI workflow activated at `.github/workflows/tests.yml`.

### Kept observations (scope decision)

- Full-raster in-memory loading will need windowed processing for real satellite scenes.
- Per-scene percentile stretch is inconsistent for cross-scene comparison (Phase 4).
- EXIF/tag metadata is recorded in reports — keep the pre-sharing review warning.
- `0.0.0.0` unauthenticated serving is demo-grade; add an auth layer before institutional exposure.

### Phase 2 — optional embedding engine

Implemented per the roadmap: documented evaluation in [`MODEL_EVALUATION.md`](MODEL_EVALUATION.md), `resnet18_sentinel2_rgb_moco` selected (CC-BY-4.0, ~45 MB), KMeans baseline preserved as default and fallback. Verified end-to-end on CPU with the real weights: pinned SHA-256, atomic download, `weights_only=True` load, hash-and-load over a single buffer (no TOCTOU). ECC supply-chain IoC scan on the repository: clean. Caveats recorded in `LIMITATIONS.md`.
