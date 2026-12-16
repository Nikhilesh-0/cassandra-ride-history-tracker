const $ = (id) => document.getElementById(id);
const map = L.map('map', {zoomControl: true}).setView([41.1579, -8.6291], 12);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '&copy; OpenStreetMap contributors', maxZoom: 19
}).addTo(map);
let routeLayer = null;
let pointLayer = null;
let markerLayer = null;

function showEmptyMap() {
  if (routeLayer) map.removeLayer(routeLayer);
  if (pointLayer) map.removeLayer(pointLayer);
  if (markerLayer) map.removeLayer(markerLayer);
  routeLayer = pointLayer = markerLayer = null;
  map.setView([41.1579, -8.6291], 12);
  $('selected-title').textContent = 'Choose a trip to view its GPS history';
  $('point-badge').textContent = 'NO GPS TRACE';
  $('point-total').textContent = '';
}

async function loadOverview() {
  try {
    const [health, metadata, drivers] = await Promise.all([
      fetch('/api/health').then(r => r.ok ? r.json() : Promise.reject()),
      fetch('/api/metadata').then(r => r.json()),
      fetch('/api/drivers').then(r => r.ok ? r.json() : Promise.reject())
    ]);
    $('db-status').textContent = 'Cassandra connected';
    document.querySelector('.status-dot').classList.add('ok');
    $('dataset-name').textContent = metadata.dataset;
    $('trip-count').textContent = Number(metadata.loaded_trips).toLocaleString();
    $('point-count').textContent = Number(metadata.loaded_points).toLocaleString();
    const select = $('driver-select');
    select.innerHTML = '<option value="">Select a taxi ID</option>';
    drivers.drivers.forEach(id => select.add(new Option(`Taxi ${id}`, id)));
    if (!drivers.drivers.length) $('trip-hint').textContent = 'No imported trips yet. Follow the README data import steps.';
  } catch (error) {
    $('db-status').textContent = 'Database unavailable';
    $('trip-count').textContent = '—';
    $('point-count').textContent = '—';
    $('trip-hint').textContent = 'Connect Cassandra and import the UCI sample to begin.';
  }
}

async function loadTrips(driverId) {
  const list = $('trip-list');
  list.innerHTML = '<div class="empty-state">Loading trips…</div>';
  showEmptyMap();
  try {
    const response = await fetch(`/api/drivers/${encodeURIComponent(driverId)}/trips`);
    if (!response.ok) throw new Error('Could not load trips');
    const data = await response.json();
    $('trip-hint').textContent = `${data.trips.length} trip${data.trips.length === 1 ? '' : 's'} in the loaded sample.`;
    if (!data.trips.length) {
      list.innerHTML = '<div class="empty-state">No trips found for this taxi.</div>';
      return;
    }
    list.innerHTML = '';
    data.trips.forEach((trip, index) => {
      const button = document.createElement('button');
      button.className = 'trip-item';
      const date = trip.started_at ? new Date(trip.started_at).toLocaleString() : 'Unknown time';
      button.innerHTML = `<span class="trip-date">${date}</span><span class="trip-meta"><span>${Number(trip.point_count).toLocaleString()} GPS points${trip.missing_data ? ' · gaps noted' : ''}</span><span>${trip.call_type || 'Trip'}</span></span>`;
      button.addEventListener('click', () => {
        document.querySelectorAll('.trip-item').forEach(item => item.classList.remove('active'));
        button.classList.add('active');
        loadLocations(trip);
      });
      list.appendChild(button);
      if (index === 0) button.click();
    });
  } catch (error) {
    list.innerHTML = '<div class="empty-state">Could not load trips. Check the API connection.</div>';
  }
}

async function loadLocations(trip) {
  $('selected-title').textContent = 'Loading recorded path…';
  try {
    const response = await fetch(`/api/trips/${encodeURIComponent(trip.trip_id)}/locations`);
    if (!response.ok) throw new Error('Could not load GPS history');
    const data = await response.json();
    const points = data.points;
    const latlngs = points.map(point => [point.latitude, point.longitude]);
    if (routeLayer) map.removeLayer(routeLayer);
    if (pointLayer) map.removeLayer(pointLayer);
    if (markerLayer) map.removeLayer(markerLayer);
    routeLayer = L.polyline(latlngs, {color: '#126c59', weight: 4, opacity: .88, lineCap: 'round'}).addTo(map);
    pointLayer = L.layerGroup(points.map(point => L.circleMarker(
      [point.latitude, point.longitude],
      {radius: 3, color: '#ffffff', weight: 1.5, fillColor: '#126c59', fillOpacity: .95}
    ).bindPopup(
      `<strong>GPS point ${point.index + 1}</strong><br>Time: ${point.time}<br>Latitude: ${point.latitude}<br>Longitude: ${point.longitude}`
    ))).addTo(map);
    const icon = (kind) => L.divIcon({className: '', html: `<span class="marker-pin marker-${kind}" style="display:block;width:13px;height:13px"></span>`, iconSize: [13,13], iconAnchor: [6,6]});
    markerLayer = L.layerGroup([
      L.marker(latlngs[0], {icon: icon('start')}).bindPopup('Trip start'),
      L.marker(latlngs[latlngs.length - 1], {icon: icon('end')}).bindPopup('Trip destination')
    ]).addTo(map);
    map.fitBounds(routeLayer.getBounds(), {padding: [30,30], maxZoom: 15});
    $('selected-title').textContent = `${new Date(trip.started_at).toLocaleString()} · Taxi ${$('driver-select').value}`;
    $('point-badge').textContent = trip.missing_data ? 'TRACE HAS GAPS' : 'RECORDED GPS TRACE';
    $('point-total').textContent = `${points.length.toLocaleString()} locations · 15 sec cadence`;
  } catch (error) {
    $('selected-title').textContent = 'Could not load GPS trace';
    $('point-badge').textContent = 'LOAD ERROR';
  }
}

$('driver-select').addEventListener('change', event => {
  if (event.target.value) loadTrips(event.target.value);
  else { $('trip-list').innerHTML = '<div class="empty-state">Trips will appear here.</div>'; showEmptyMap(); }
});
loadOverview();
