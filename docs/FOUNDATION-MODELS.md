# Adaptadores para modelos fundamentais geoespaciais

## Estado real

O contrato plugável está em `src/aurora_geointelligence/foundation_models.py`.
A primeira implementação concreta é `RandomForestSpectralAdapter`, em
`classical_models.py`: um classificador supervisionado scikit-learn executado
em CPU, treinado localmente com amostras e rótulos fornecidos pelo operador.
Ele é um backbone clássico funcional, **não** um modelo pré-treinado nem um
foundation model. O adaptador não inclui pesos, não baixa checkpoints e não
atribui semântica a dados sem rótulos de referência.

Prithvi, SatMAE e Clay ainda não estão integrados. O registro de adaptadores
continua vazio até que o operador registre explicitamente uma instância
treinada. Importar o pacote não carrega modelos nem dispara operações de rede.
O núcleo obrigatório continua sem PyTorch ou Transformers.

## Contrato

Cada adaptador concreto deve expor `metadata: ModelMetadata` e implementar
`predict(ModelInput)`. O contrato exige:

- arquitetura e licença declaradas;
- sensores e nomes/ordem das bandas suportados;
- entrada numérica finita em formato H x W x C;
- saída numérica finita preservando H x W;
- pesos em caminho local explícito e SHA-256 verificado antes do carregamento;
- dependências de framework opcionais, importadas apenas pelo adaptador concreto.

Exemplo de integração futura:

~~~python
from aurora_geointelligence.foundation_models import (
    ModelInput, ModelMetadata, register_adapter, run_adapter,
)

# Implementar esta classe em um pacote opcional, não no núcleo obrigatório.
class MyLocalAdapter:
    metadata = ModelMetadata(
        adapter_id="organization/model-v1",
        display_name="Modelo local",
        architecture="Arquitetura e versão",
        license="Licença confirmada",
        supported_sensors=("SENTINEL-2",),
        input_bands=("B02", "B03", "B04", "B08"),
        framework="pytorch (optional)",
        weights_path="/models/model.safetensors",
        weights_sha256="<64 caracteres hexadecimais verificados>",
    )

    def predict(self, scene):
        # Carregar checkpoint local e executar inferência CPU.
        # Implementar normalização, patching e pós-processamento documentados.
        raise NotImplementedError

register_adapter(MyLocalAdapter())
result = run_adapter(
    "organization/model-v1",
    ModelInput(tile_array, "SENTINEL-2", ("B02", "B03", "B04", "B08")),
)
~~~

O exemplo é um esqueleto de integração, não um adaptador funcional de satélite.
Não use o SHA de exemplo nem declare compatibilidade de sensor sem verificar a
documentação oficial e os pesos exatos.

## Uso do primeiro backbone CPU

```python
import numpy as np
from aurora_geointelligence.classical_models import (
    RandomForestSpectralAdapter, register_random_forest_adapter,
)
from aurora_geointelligence.foundation_models import ModelInput, run_adapter

# Cada linha representa um pixel rotulado; a ordem das colunas deve corresponder
# exatamente a B02, B03, B04, B08. Substitua estes arrays por amostras verificadas.
features = np.asarray(reference_features, dtype=np.float32)
labels = np.asarray(reference_labels)
adapter = RandomForestSpectralAdapter(
    sensor="SENTINEL-2",
    bands=("B02", "B03", "B04", "B08"),
).fit(features, labels)
register_random_forest_adapter(adapter)

scene = ModelInput(
    tile_array,
    sensor="SENTINEL-2",
    band_names=("B02", "B03", "B04", "B08"),
)
prediction = run_adapter("sklearn/random-forest-spectral-v1", scene)
```

O exemplo exige variáveis de referência e uma cena já preparadas pelo operador.
Não use dados sintéticos para alegar desempenho ambiental. Antes de interpretar
resultados, faça holdout espacial, registre a origem dos rótulos e reporte
métricas por classe. O módulo `model_validation.py` oferece um protocolo
separado de avaliação RandomForest com grupos espaciais.

## Checklist antes de aceitar Prithvi, SatMAE, Clay ou outro modelo

1. Confirmar URL e versão oficial do código e checkpoint.
2. Revisar licença de código, pesos e dados de pré-treinamento para o uso pretendido.
3. Registrar arquitetura, revisão, SHA-256 e tamanho do checkpoint.
4. Confirmar sensor, bandas, ordem, resolução, escala, normalização e máscara nodata.
5. Definir tamanho de patch, sobreposição, padding e estratégia de mosaico.
6. Medir RAM de pico, tempo por megapixel e throughput em CPU real.
7. Testar saída em dados sintéticos e em um conjunto aberto compatível.
8. Comparar com baseline simples e relatar métricas por classe e separação espacial.
9. Registrar limitações, proveniência e licença no relatório.

## Política operacional

- Não baixar pesos automaticamente.
- Não incluir checkpoints grandes no Git.
- Não instalar PyTorch/Transformers como dependências obrigatórias.
- Não alegar que um modelo foi integrado apenas porque seu nome aparece no roadmap.
- Se o adaptador não declarar licença, sensor, bandas ou hash dos pesos, bloquear a
  execução em vez de adivinhar.
