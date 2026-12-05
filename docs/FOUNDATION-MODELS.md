# Adaptadores para modelos fundamentais geoespaciais

## Estado real

Este repositório possui um contrato de integração opcional em
`src/aurora_geointelligence/foundation_models.py`. Ele **não inclui** pesos nem
implementações prontas de Prithvi, SatMAE ou Clay. O registro começa vazio e
nenhum download de modelo é iniciado automaticamente. O núcleo CPU-first e o
MiniBatchKMeans continuam funcionando sem PyTorch, Transformers ou checkpoints.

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
