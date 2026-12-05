// Aurora GeoIntelligence XAI — Minas Gerais / MapBiomas Collection 11
// Exporta duas bandas anuais (2020 e 2025) como GeoTIFF para o Google Drive.
// Execute em https://code.earthengine.google.com/ com conta Google Earth Engine habilitada.
//
// IMPORTANT:
// - O asset e a legenda são do MapBiomas, não resultados do Aurora.
// - O limite GAUL abaixo é apenas um recorte operacional inicial.
// - Para avaliação oficial, recorte/alinha os rasters com a Malha Municipal IBGE 2025.
// - Confira a licença/atribuição e registre a data de exportação.

var ASSET_ID =
  'projects/mapbiomas-public/assets/brazil/lulc/collection11/mapbiomas_brazil_collection11_coverage_v3';

var YEARS = [2020, 2025];
var SCALE_METERS = 30;
var DRIVE_FOLDER = 'AURORA_MG_MAPBIOMAS_C11';

// Recorte inicial operacional. Não usar esse limite como limite administrativo oficial.
// A etapa posterior deve aplicar a Malha Municipal Digital IBGE 2025 (UF 31).
var mg = ee.FeatureCollection('FAO/GAUL/2015/level1')
  .filter(ee.Filter.eq('ADM0_NAME', 'Brazil'))
  .filter(ee.Filter.eq('ADM1_NAME', 'Minas Gerais'));

print('Feições de recorte Minas Gerais (GAUL operacional)', mg.size());
print('Asset MapBiomas C11', ASSET_ID);

var collection = ee.Image(ASSET_ID);
print('Bandas disponíveis', collection.bandNames());

Map.centerObject(mg, 6);
Map.addLayer(mg.style({color: 'yellow', fillColor: '00000000'}), {}, 'MG - recorte operacional');

YEARS.forEach(function(year) {
  var band = 'classification_' + year;
  var image = collection.select(band).clip(mg.geometry()).toInt16();

  Map.addLayer(image, {}, 'MapBiomas C11 ' + year, false);

  Export.image.toDrive({
    image: image,
    description: 'AURORA_MG_MAPBIOMAS_C11_' + year,
    folder: DRIVE_FOLDER,
    fileNamePrefix: 'mapbiomas_mg_c11_' + year + '_30m_gaul_clip',
    region: mg.geometry(),
    scale: SCALE_METERS,
    maxPixels: 1e13,
    fileFormat: 'GeoTIFF',
    formatOptions: {cloudOptimized: true}
  });
});

print('Tarefas de exportação criadas. Abra Tasks e clique RUN em cada ano.');
print('Após baixar, registre SHA-256, CRS, transform, NoData e alinhe com IBGE MMD 2025 antes da avaliação.');
