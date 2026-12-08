// Zentrale Konstanten der App. Den App-Namen hier ändern – er wird überall verwendet.
export const APP = {
  name: 'ROBERTS WETTER',
  nameTeil1: 'ROBERTS',
  nameTeil2: 'WETTER',
  version: '1.0.0',
  startOrt: { name: 'Rostock', region: 'Mecklenburg-Vorpommern', land: 'Deutschland', landCode: 'DE', lat: 54.0887, lon: 12.1405, tz: 'Europe/Berlin', hoehe: 13 },
};

// Datenquellen-URLs (alle gegen echte Server geprüft, siehe README „Datenquellen“).
export const URLS = {
  mosmixL: id => `https://opendata.dwd.de/weather/local_forecasts/mos/MOSMIX_L/single_stations/${id}/kml/MOSMIX_L_LATEST_${id}.kmz`,
  mosmixS: 'https://opendata.dwd.de/weather/local_forecasts/mos/MOSMIX_S/all_stations/kml/MOSMIX_S_LATEST_240.kmz',
  stationsKatalog: 'https://www.dwd.de/DE/leistungen/met_verfahren_mosmix/mosmix_stationskatalog.cfg?view=nasPublication&nn=16102',
  poi: id => `https://opendata.dwd.de/weather/weather_reports/poi/${id}-BEOB.csv`,
  radarRV: 'https://opendata.dwd.de/weather/radar/composite/rv/composite_rv_LATEST.tar',
  warnWfs: (lat, lon) => 'https://maps.dwd.de/geoserver/dwd/ows?service=WFS&version=2.0.0&request=GetFeature&typeName=dwd:Warnungen_Gemeinden&outputFormat=application/json'
    + '&propertyName=AREADESC,NAME,WARNCELLID,IDENTIFIER,MSGTYPE,STATUS,EVENT,URGENCY,SEVERITY,CERTAINTY,EC_GROUP,EC_II,EC_AREA_COLOR,ONSET,EXPIRES,SENT,HEADLINE,DESCRIPTION,INSTRUCTION,PARAMETERNAME,PARAMETERVALUE'
    + '&CQL_FILTER=' + encodeURIComponent(`INTERSECTS(THE_GEOM,POINT(${lat.toFixed(4)} ${lon.toFixed(4)}))`),
  uvi: 'https://opendata.dwd.de/climate_environment/health/alerts/uvi.json',
  pollen: 'https://opendata.dwd.de/climate_environment/health/alerts/s31fg.json',
  icon: (lat, lon, tz) => 'https://api.open-meteo.com/v1/dwd-icon?latitude=' + lat.toFixed(4) + '&longitude=' + lon.toFixed(4)
    + '&hourly=temperature_2m,dew_point_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,snowfall,showers,weather_code,cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,pressure_msl,wind_speed_10m,wind_direction_10m,wind_gusts_10m,wind_speed_80m,wind_speed_120m,wind_direction_80m,wind_direction_120m,cape,freezing_level_height,snowfall_height,is_day,sunshine_duration'
    + '&past_hours=6&forecast_days=8&timezone=GMT&wind_speed_unit=kmh',
  iconMulti: (pts) => 'https://api.open-meteo.com/v1/dwd-icon?latitude=' + pts.map(p => p.lat.toFixed(3)).join(',')
    + '&longitude=' + pts.map(p => p.lon.toFixed(3)).join(',')
    + '&current=temperature_2m,weather_code,is_day,cloud_cover&timezone=GMT',
  // Favoritenorte für ROAT's Sidebar (DWD ICON, aktueller Zeitschritt)
  sidebarMulti: (pts) => 'https://api.open-meteo.com/v1/dwd-icon?latitude=' + pts.map(p => p.lat.toFixed(3)).join(',')
    + '&longitude=' + pts.map(p => p.lon.toFixed(3)).join(',')
    + '&current=temperature_2m,relative_humidity_2m,precipitation,weather_code,cloud_cover,is_day,wind_speed_10m,wind_direction_10m,wind_gusts_10m'
    + '&wind_speed_unit=kmh&timezone=GMT',
  iconLinie: (pts) => 'https://api.open-meteo.com/v1/dwd-icon?latitude=' + pts.map(p => p.lat.toFixed(3)).join(',')
    + '&longitude=' + pts.map(p => p.lon.toFixed(3)).join(',')
    + '&hourly=cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation&forecast_days=3&timezone=GMT',
  ensemble: (lat, lon, tz) => 'https://ensemble-api.open-meteo.com/v1/ensemble?latitude=' + lat.toFixed(3) + '&longitude=' + lon.toFixed(3)
    + '&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&models=ecmwf_ifs025,gfs025&forecast_days=16&timezone=' + encodeURIComponent(tz || 'auto'),
  geocode: (q) => 'https://geocoding-api.open-meteo.com/v1/search?name=' + encodeURIComponent(q) + '&count=10&language=de&format=json',
  elevation: (lat, lon) => `https://api.open-meteo.com/v1/elevation?latitude=${lat.toFixed(4)}&longitude=${lon.toFixed(4)}`,
  kp: 'https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json',
};

// Abrufrhythmus in Sekunden (Server schonen)
export const MAXAGE = {
  katalog: 7 * 86400, mosmixL: 1800, mosmixS: 3 * 3600, poi: 600, radar: 240, warn: 240,
  icon: 1800, ensemble: 6 * 3600, health: 3 * 3600, geocode: 30 * 86400, elevation: 365 * 86400, karteStaedte: 1800, linie: 3 * 3600, kp: 3 * 3600, sidebar: 240,
};

// GeoServer-Layer (per GetCapabilities am 07.12.2026 ermittelt)
export const WMS_LAYER = {
  radar: 'dwd:Radar_rv_product_1x1km_ger',
  satellit: 'dwd:Satellite_meteosat_1km_euat_rgb_day_hrv_and_night_ir108_3h',
  temperatur: 'dwd:Icon_reg025_fd_sl_T2M',
  wind: 'dwd:Icon_reg025_fd_sl_UV10M',
  warnungen: 'dwd:Warnungen_Gemeinden',
  niederschlag24: 'dwd:SF-Produkt',
};

// Städte für die Deutschlandkarte
export const KARTEN_STAEDTE = [
  ['Hamburg', 53.551, 9.994], ['Berlin', 52.520, 13.405], ['München', 48.137, 11.575], ['Köln', 50.938, 6.960],
  ['Frankfurt', 50.110, 8.682], ['Stuttgart', 48.776, 9.183], ['Dresden', 51.051, 13.738], ['Leipzig', 51.340, 12.375],
  ['Hannover', 52.375, 9.732], ['Bremen', 53.079, 8.802], ['Nürnberg', 49.452, 11.077], ['Kiel', 54.323, 10.123],
  ['Rostock', 54.089, 12.141], ['Erfurt', 50.978, 11.029], ['Magdeburg', 52.121, 11.628], ['Schwerin', 53.636, 11.401],
  ['Düsseldorf', 51.227, 6.773], ['Freiburg', 47.999, 7.842], ['Saarbrücken', 49.240, 6.997], ['Kassel', 51.312, 9.480],
  ['Regensburg', 49.013, 12.102], ['Greifswald', 54.093, 13.387], ['Cottbus', 51.756, 14.333], ['Osnabrück', 52.279, 8.047],
];
