"""AURORA GEOINTELLIGENCE COMMAND CENTER — CPU-first Gradio demo."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_UPLOAD_MB = max(1, int(os.getenv("AURORA_MAX_UPLOAD_MB", "100")))
sys.path.insert(0, str(ROOT / "src"))

import gradio as gr
import matplotlib.pyplot as plt
import rasterio
from aurora_geointelligence.core import run_analysis
from aurora_geointelligence.environmental_evidence import (
    inspect_raster, run_change_detection, run_sentinel2_ndvi_change,
)
from aurora_geointelligence.data_catalog import search_sentinel2_l2a
from aurora_geointelligence.environmental_validation import evaluate_change_against_reference
from aurora_geointelligence.sentinel2_ingest import build_sentinel2_stack


def analyze(upload, n_clusters, index_type, band_a, band_b):
    if not upload:
        raise gr.Error("Envie uma imagem PNG, JPEG, TIFF ou GeoTIFF.")
    try:
        return run_analysis(
            upload,
            int(n_clusters),
            index_type or None,
            int(band_a) if band_a is not None else None,
            int(band_b) if band_b is not None else None,
        )
    except (ValueError, OSError) as exc:
        raise gr.Error(str(exc)) from exc
    except Exception as exc:  # keep UI errors legible; details remain in server logs
        print(f"Analysis failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise gr.Error("A análise falhou. Verifique o formato e os parâmetros da imagem.") from exc


def inspect_environment(upload):
    if not upload:
        raise gr.Error("Envie um GeoTIFF para inspeção.")
    try:
        return json.dumps(inspect_raster(upload), ensure_ascii=False, indent=2)
    except Exception as exc:
        raise gr.Error(f"Falha na inspeção: {exc}") from exc


def compare_environment(before, after, threshold):
    if not before or not after:
        raise gr.Error("Envie as duas cenas GeoTIFF.")
    delta_fd, delta_name = tempfile.mkstemp(prefix="aurora_delta_", suffix=".tif")
    mask_fd, mask_name = tempfile.mkstemp(prefix="aurora_mask_", suffix=".tif")
    os.close(delta_fd)
    os.close(mask_fd)
    Path(delta_name).unlink(missing_ok=True)
    Path(mask_name).unlink(missing_ok=True)
    try:
        report = run_change_detection(
            before, after, delta_name, mask_name,
            threshold=float(threshold), band=1,
        )
        return json.dumps(report, ensure_ascii=False, indent=2), delta_name, mask_name
    except Exception as exc:
        Path(delta_name).unlink(missing_ok=True)
        Path(mask_name).unlink(missing_ok=True)
        raise gr.Error(f"Falha na comparação: {exc}") from exc


def create_delta_preview(raster_path):
    fd, preview_path = tempfile.mkstemp(prefix="aurora_delta_preview_", suffix=".png")
    os.close(fd)
    try:
        with rasterio.open(raster_path) as dataset:
            height = min(dataset.height, 1200)
            width = min(dataset.width, 1200)
            data = dataset.read(
                1, out_shape=(height, width), masked=True,
                resampling=rasterio.enums.Resampling.nearest,
            )
            bounds = dataset.bounds
            crs_label = dataset.crs.to_string() if dataset.crs else "CRS não informado"
        fig, ax = plt.subplots(figsize=(10, 7), constrained_layout=True)
        image = ax.imshow(
            data, extent=(bounds.left, bounds.right, bounds.bottom, bounds.top),
            origin="upper", cmap="RdYlGn",
        )
        ax.set_title("Aurora GeoIntelligence | Diferença temporal de NDVI")
        ax.set_xlabel("Coordenada X")
        ax.set_ylabel("Coordenada Y")
        fig.colorbar(image, ax=ax, label="NDVI posterior - anterior")
        fig.text(0.01, 0.01, crs_label, fontsize=8)
        fig.savefig(preview_path, dpi=130)
        plt.close(fig)
        return preview_path
    except Exception:
        Path(preview_path).unlink(missing_ok=True)
        raise


def run_amazon_monitoring(before, after, red_band, nir_band, scl_band, threshold):
    if not before or not after:
        raise gr.Error("Envie as duas cenas Sentinel-2 L2A preparadas.")
    names = ["ndvi_before", "ndvi_after", "ndvi_delta", "ndvi_decline_mask"]
    outputs = []
    for name in names:
        fd, path = tempfile.mkstemp(prefix=f"aurora_{name}_", suffix=".tif")
        os.close(fd)
        Path(path).unlink(missing_ok=True)
        outputs.append(path)
    try:
        report = run_sentinel2_ndvi_change(
            before, after, *outputs,
            red_band=int(red_band), nir_band=int(nir_band),
            scl_band=int(scl_band) if scl_band else None,
            ndvi_drop_threshold=float(threshold),
        )
        preview = create_delta_preview(outputs[2])
        return json.dumps(report, ensure_ascii=False, indent=2), *outputs, preview
    except Exception as exc:
        for path in outputs:
            Path(path).unlink(missing_ok=True)
        raise gr.Error(f"Falha no fluxo de monitoramento: {exc}") from exc


def discover_sentinel2(west, south, east, north, start_date, end_date, max_cloud, limit):
    try:
        result = search_sentinel2_l2a(
            (west, south, east, north), start_date, end_date,
            max_cloud_cover=float(max_cloud), limit=int(limit),
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
    except Exception as exc:
        raise gr.Error(f"Falha na descoberta Sentinel-2: {exc}") from exc


def assemble_sentinel2_assets(red_href, nir_href, scl_href):
    if not all((red_href, nir_href, scl_href)):
        raise gr.Error("Informe os links HTTPS dos assets B04, B08 e SCL retornados pela busca STAC.")
    fd, output_path = tempfile.mkstemp(prefix="aurora_sentinel2_stack_", suffix=".tif")
    os.close(fd)
    Path(output_path).unlink(missing_ok=True)
    try:
        report = build_sentinel2_stack(red_href.strip(), nir_href.strip(), scl_href.strip(), output_path)
        return json.dumps(report, ensure_ascii=False, indent=2), output_path
    except Exception as exc:
        Path(output_path).unlink(missing_ok=True)
        raise gr.Error(f"Falha ao montar stack Sentinel-2: {exc}") from exc


def validate_mapbiomas(predicted, reference_before, reference_after, forest_codes):
    if not all((predicted, reference_before, reference_after)):
        raise gr.Error("Envie a máscara prevista e os dois mapas anuais de referência.")
    try:
        codes = tuple(sorted({int(value.strip()) for value in forest_codes.split(",") if value.strip()}))
        if not codes:
            raise ValueError("Informe ao menos um código de classe florestal.")
        report = evaluate_change_against_reference(
            predicted, reference_before, reference_after, forest_class_codes=codes,
        )
        return json.dumps(report, ensure_ascii=False, indent=2)
    except Exception as exc:
        raise gr.Error(f"Falha na validação de referência: {exc}") from exc


with gr.Blocks(title="AURORA GEOINTELLIGENCE COMMAND CENTER", theme=gr.themes.Soft(primary_hue="emerald", secondary_hue="cyan"), analytics_enabled=False, css="""
.gradio-container {max-width: 1280px !important; margin: auto; background: #07111f; color: #e9f3fb}
#aurora-header {background: linear-gradient(115deg,#0b1c2b,#0c3440); border: 1px solid #17485a; border-radius: 18px; padding: 24px}
#aurora-header h1 {color:#f5fbff; margin-bottom: 6px}
#aurora-header p {color:#b4d4df; margin: 0}
footer {display:none !important}
""") as demo:
    gr.Markdown("""
    <div id="aurora-header">
      <h1>AURORA GEOINTELLIGENCE COMMAND CENTER</h1>
      <p>Sovereign Multimodal Earth Intelligence · MVP de pesquisa da Impulso Digital Soluções em I.A. Ltda.</p>
    </div>
    """)
    gr.Markdown("""
    **Transparência científica:** a segmentação padrão agrupa cores com MiniBatchKMeans e não atribui classes semânticas. O sistema não declara acurácia porque não há rótulos de referência. Índices espectrais só são calculados quando as bandas são selecionadas pelo pesquisador.
    """)
    with gr.Row():
        with gr.Column(scale=1):
            upload = gr.File(label="Imagem de entrada", file_types=[".png", ".jpg", ".jpeg", ".tif", ".tiff"], type="filepath")
            clusters = gr.Slider(2, 8, value=5, step=1, label="Número de grupos visuais (2–8)")
            index_type = gr.Dropdown(choices=["Nenhum", "NDVI", "MNDWI"], value="Nenhum", label="Índice espectral opcional")
            with gr.Row():
                band_a = gr.Number(value=1, precision=0, label="Banda A (1-based)")
                band_b = gr.Number(value=2, precision=0, label="Banda B (1-based)")
            gr.Markdown("NDVI: A=NIR, B=vermelho. MNDWI: A=verde, B=SWIR. A semântica não é inferida. Para RGB simples, mantenha “Nenhum”.")
            run = gr.Button("Executar análise", variant="primary")
        with gr.Column(scale=2):
            original = gr.Image(label="Pré-visualização da imagem", type="pil")
            overlay = gr.Image(label="Sobreposição de grupos visuais (não semânticos)", type="pil")
            index_view = gr.Image(label="Visualização do índice espectral (se solicitado)", type="pil")
            download = gr.File(label="Baixar pacote de resultados (JSON + PNG)")
            report = gr.Code(label="Relatório rastreável (JSON)", language="json", lines=18)
    run.click(analyze, inputs=[upload, clusters, index_type, band_a, band_b], outputs=[original, overlay, index_view, download, report])

    gr.Markdown("## Evidências ambientais e análise multitemporal")
    gr.Markdown("Inspeção e comparação numérica de GeoTIFFs alinhados. A diferença de bandas não equivale, por si só, à classificação de desmatamento ou degradação.")
    with gr.Row():
        with gr.Column():
            quality_input = gr.File(label="GeoTIFF para inspeção de qualidade", file_types=[".tif", ".tiff"], type="filepath")
            quality_button = gr.Button("Inspecionar raster")
            quality_report = gr.Code(label="Relatório de qualidade e proveniência", language="json", lines=16)
            quality_button.click(inspect_environment, inputs=quality_input, outputs=quality_report)
        with gr.Column():
            before_input = gr.File(label="Cena anterior (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            after_input = gr.File(label="Cena posterior (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            change_threshold = gr.Number(value=0.1, minimum=0.000001, label="Limiar absoluto da diferença da banda 1")
            change_button = gr.Button("Comparar cenas", variant="primary")
            change_report = gr.Code(label="Relatório de mudança e limitações", language="json", lines=16)
            delta_download = gr.File(label="Raster de diferença")
            mask_download = gr.File(label="Máscara binária de alteração")
            change_button.click(
                compare_environment,
                inputs=[before_input, after_input, change_threshold],
                outputs=[change_report, delta_download, mask_download],
            )

    gr.Markdown("## Monitoramento de vegetação: fluxo Sentinel-2 L2A")
    gr.Markdown(
        "Fluxo de evidências NDVI para duas cenas previamente corrigidas atmosfericamente, "
        "co-registradas e empilhadas na mesma grade. Informe os índices das bandas no GeoTIFF. "
        "A saída indica queda de NDVI, não confirma desmatamento."
    )
    with gr.Row():
        with gr.Column():
            s2_before = gr.File(label="Cena anterior empilhada (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            s2_after = gr.File(label="Cena posterior empilhada (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            with gr.Row():
                s2_red_band = gr.Number(value=1, precision=0, minimum=1, label="Banda vermelha (1-based)")
                s2_nir_band = gr.Number(value=2, precision=0, minimum=1, label="Banda NIR (1-based)")
                s2_scl_band = gr.Number(value=3, precision=0, minimum=0, label="Banda SCL (0 = não incluída)")
            s2_threshold = gr.Slider(0.05, 0.8, value=0.2, step=0.01, label="Limiar de queda do NDVI")
            s2_run = gr.Button("Executar monitoramento NDVI", variant="primary")
        with gr.Column():
            s2_report = gr.Code(label="Relatório científico e proveniência", language="json", lines=20)
            s2_ndvi_before = gr.File(label="NDVI anterior")
            s2_ndvi_after = gr.File(label="NDVI posterior")
            s2_delta = gr.File(label="Diferença NDVI")
            s2_mask = gr.File(label="Máscara de queda NDVI")
            s2_map = gr.Image(label="Pré-visualização cartográfica da diferença NDVI", type="filepath")
    s2_run.click(
        run_amazon_monitoring,
        inputs=[s2_before, s2_after, s2_red_band, s2_nir_band, s2_scl_band, s2_threshold],
        outputs=[s2_report, s2_ndvi_before, s2_ndvi_after, s2_delta, s2_mask, s2_map],
    )


    gr.Markdown("## Catálogo de dados e aquisição de cenas")
    gr.Markdown(
        "Busca metadados públicos Sentinel-2 L2A via STAC Earth Search. "
        "A consulta não baixa os pixels: ela retorna cenas, datas, nuvens e links dos assets disponíveis."
    )
    with gr.Row():
        with gr.Column():
            gr.Markdown("**Área de interesse (WGS84 / EPSG:4326)**")
            with gr.Row():
                stac_west = gr.Number(value=-60.0, label="Oeste")
                stac_south = gr.Number(value=-10.0, label="Sul")
            with gr.Row():
                stac_east = gr.Number(value=-59.0, label="Leste")
                stac_north = gr.Number(value=-9.0, label="Norte")
            with gr.Row():
                stac_start = gr.Textbox(value="2025-06-01", label="Data inicial (AAAA-MM-DD)")
                stac_end = gr.Textbox(value="2025-09-30", label="Data final (AAAA-MM-DD)")
            stac_cloud = gr.Slider(0, 100, value=30, step=1, label="Cobertura máxima de nuvens (%)")
            stac_limit = gr.Slider(1, 50, value=10, step=1, label="Máximo de cenas")
            stac_button = gr.Button("Buscar cenas Sentinel-2", variant="primary")
        with gr.Column():
            stac_report = gr.Code(label="Resultados STAC e links dos assets", language="json", lines=22)
    stac_button.click(
        discover_sentinel2,
        inputs=[stac_west, stac_south, stac_east, stac_north, stac_start, stac_end, stac_cloud, stac_limit],
        outputs=stac_report,
    )


    gr.Markdown("## Montagem automática de stack Sentinel-2")
    gr.Markdown(
        "Copie os links HTTPS dos assets B04 (red), B08 (NIR) e SCL de uma cena encontrada acima. "
        "O Aurora lê os COGs por janelas, usa a grade B04 como referência, reamostra B08 por bilinear "
        "e SCL por vizinho mais próximo. O stack resultante pode ser enviado diretamente ao monitoramento NDVI."
    )
    with gr.Row():
        with gr.Column():
            asset_red = gr.Textbox(label="URL asset B04 / red")
            asset_nir = gr.Textbox(label="URL asset B08 / NIR")
            asset_scl = gr.Textbox(label="URL asset SCL")
            assemble_button = gr.Button("Montar stack Sentinel-2", variant="primary")
        with gr.Column():
            assemble_report = gr.Code(label="Relatório de aquisição e alinhamento", language="json", lines=18)
            assembled_stack = gr.File(label="Stack multibanda pronto para análise")
    assemble_button.click(
        assemble_sentinel2_assets,
        inputs=[asset_red, asset_nir, asset_scl],
        outputs=[assemble_report, assembled_stack],
    )

    gr.Markdown("## Validação independente com MapBiomas")
    gr.Markdown(
        "Compare a máscara binária do Aurora com dois mapas anuais MapBiomas. "
        "A transição de referência é definida como floresta no ano inicial e não floresta no ano final. "
        "Confira os códigos da legenda e a coleção antes de executar."
    )
    with gr.Row():
        with gr.Column():
            predicted_mask = gr.File(label="Máscara prevista pelo Aurora (0, 1, 255)", file_types=[".tif", ".tiff"], type="filepath")
            mapbiomas_before = gr.File(label="MapBiomas: ano inicial (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            mapbiomas_after = gr.File(label="MapBiomas: ano final (GeoTIFF)", file_types=[".tif", ".tiff"], type="filepath")
            forest_codes = gr.Textbox(value="", placeholder="Ex.: códigos conferidos na legenda", label="Códigos das classes florestais, separados por vírgula")
            validate_button = gr.Button("Calcular métricas de validação", variant="primary")
        with gr.Column():
            validation_report = gr.Code(label="Matriz de confusão e métricas", language="json", lines=22)
    validate_button.click(
        validate_mapbiomas,
        inputs=[predicted_mask, mapbiomas_before, mapbiomas_after, forest_codes],
        outputs=validation_report,
    )
    gr.Markdown(
        "**Fontes oficiais:** [MapBiomas downloads](https://brasil.mapbiomas.org/downloads/) · "
        "[MapBiomas Cobertura 30m / Coleção 11](https://brasil.mapbiomas.org/iniciativas-e-produtos/cobertura-e-uso-da-terra/cobertura-30m/cobertura/) · "
        "[Earth Search STAC](https://earth-search.aws.element84.com/v1)"
    )

    gr.Markdown("**Desenvolvido no Brasil pela Impulso Digital Soluções em I.A. Ltda.** · Plataforma de pesquisa geoespacial; não é ferramenta de decisão ambiental validada.")

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=2).launch(server_name="0.0.0.0", server_port=int(os.getenv("PORT", "7860")), max_file_size=f"{MAX_UPLOAD_MB}mb")
