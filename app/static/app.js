// State
const state = {
  metadata: null,
  sessions: [],
  currentSession: null
};

// DOM Elements
const elements = {
  tabs: document.querySelectorAll('.tab-btn'),
  contents: document.querySelectorAll('.tab-content'),
  subsInput: document.getElementById('subs'),
  timeSelect: document.getElementById('timerange'),
  filterType: document.getElementById('filterType'),
  filterName: document.getElementById('filterName'),
  refreshBtn: document.getElementById('refresh'),
  sessionSelect: document.getElementById('sessionSelect'),
  topicEl: document.getElementById('topic'),
  entitiesEl: document.getElementById('entities'),
  postsEl: document.getElementById('posts'),
  newsEl: document.getElementById('news'),
  standingsEl: document.getElementById('standings'),
  analysisContent: document.getElementById('analysis-content'),
  // Head-to-Head
  h2hSession: document.getElementById('h2h-session'),
  driver1: document.getElementById('driver1'),
  driver2: document.getElementById('driver2'),
  compareBtn: document.getElementById('compareBtn'),
  h2hContent: document.getElementById('h2h-content'),
  // Season Analytics
  loadSeasonBtn: document.getElementById('loadSeasonBtn'),
  seasonContent: document.getElementById('season-content')
};

// Initialization
async function init() {
  setupTabs();
  await loadMetadata();
  await loadSessions();

  // Initial loads
  loadStandings();

  // Event Listeners
  elements.refreshBtn.addEventListener('click', refreshTrends);
  elements.sessionSelect.addEventListener('change', (e) => loadSessionAnalysis(e.target.value));

  // Head-to-Head Listeners
  elements.h2hSession.addEventListener('change', (e) => loadDrivers(e.target.value));
  elements.compareBtn.addEventListener('click', runComparison);

  // Season Listeners
  elements.loadSeasonBtn.addEventListener('click', loadSeasonAnalysis);

  const syncBtn = document.getElementById('syncBtn');
  if (syncBtn) {
    syncBtn.addEventListener('click', async () => {
      if (!confirm('This will check for the latest race data and analyze it. It may take a few minutes. Continue?')) return;

      syncBtn.disabled = true;
      syncBtn.textContent = 'Syncing...';

      try {
        const r = await fetch('/api/f1/sync', { method: 'POST' });
        if (r.ok) {
          alert('Sync started in background. Check back in a few minutes.');
        } else {
          alert('Failed to start sync.');
        }
      } catch (e) {
        console.error(e);
        alert('Error starting sync.');
      } finally {
        setTimeout(() => {
          syncBtn.disabled = false;
          syncBtn.textContent = 'Sync Data';
          loadSessions(); // Reload session list
        }, 5000);
      }
    });
  }
}

function setupTabs() {
  elements.tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      // Deactivate all
      elements.tabs.forEach(t => t.classList.remove('active'));
      elements.contents.forEach(c => c.classList.remove('active'));

      // Activate clicked
      tab.classList.add('active');
      const targetId = tab.dataset.tab;
      document.getElementById(targetId).classList.add('active');

      // Resize charts if needed when tab becomes visible
      window.dispatchEvent(new Event('resize'));
    });
  });
}

// --- UI Helpers ---

function showSkeleton(container, type = 'text', count = 3) {
  let html = '';
  for (let i = 0; i < count; i++) {
    if (type === 'chip') {
      html += '<div class="skeleton skeleton-chip"></div>';
    } else if (type === 'post') {
      html += `
        <li style="border-bottom: 1px solid rgba(255,255,255,0.05); padding: 16px 0;">
          <div class="skeleton skeleton-text" style="width: 30%;"></div>
          <div class="skeleton skeleton-title"></div>
        </li>`;
    } else if (type === 'news') {
      html += `
        <li style="border-bottom: 1px solid rgba(255,255,255,0.05); padding: 16px 0;">
          <div class="skeleton skeleton-title" style="width: 80%;"></div>
          <div class="skeleton skeleton-text" style="width: 40%;"></div>
        </li>`;
    } else {
      html += '<div class="skeleton skeleton-text"></div>';
    }
  }

  if (type === 'chip') {
    container.innerHTML = `<div class="chips">${html}</div>`;
  } else if (type === 'post' || type === 'news') {
    container.innerHTML = `<ul>${html}</ul>`;
  } else {
    container.innerHTML = html;
  }
}

// --- API Calls ---

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  let payload = null;

  try {
    payload = await response.json();
  } catch (error) {
    payload = null;
  }

  if (!response.ok) {
    const detail = payload && typeof payload === 'object' ? payload.detail : null;
    throw new Error(detail || `Request failed (${response.status})`);
  }

  return payload;
}

async function loadMetadata() {
  try {
    const meta = await fetchJson('/api/metadata');
    state.metadata = meta;

    // Populate inputs
    if (meta.defaultSubreddits) elements.subsInput.value = meta.defaultSubreddits.join(',');
    if (meta.timeRanges) {
      elements.timeSelect.innerHTML = meta.timeRanges.map(t => `<option value="${t}">${t}</option>`).join('');
      elements.timeSelect.value = 'week';
    }
  } catch (e) {
    console.error(e);
  }
}

async function loadSessions() {
  try {
    const sessions = await fetchJson('/api/f1/sessions');
    state.sessions = sessions;

    if (sessions.length > 0) {
      const options = sessions.map(s => `<option value="${s}">${formatSessionName(s)}</option>`).join('');
      elements.sessionSelect.innerHTML = options;
      elements.h2hSession.innerHTML = options;

      const selectedSession =
        state.currentSession && sessions.includes(state.currentSession)
          ? state.currentSession
          : sessions[0];
      elements.sessionSelect.value = selectedSession;
      elements.h2hSession.value = selectedSession;

      // Only load if not already loaded or if current selection is invalid
      if (selectedSession !== state.currentSession) {
        loadSessionAnalysis(selectedSession);
      }
      loadDrivers(selectedSession);
    } else {
      elements.sessionSelect.innerHTML = '<option value="">No sessions found</option>';
      elements.h2hSession.innerHTML = '<option value="">No sessions found</option>';
      elements.analysisContent.innerHTML = `
        <div class="empty-state">
          <h3>No Analysis Data Found</h3>
          <p>Run <code>fetch_f1_data.py</code> and <code>analyze_f1_data.py</code> or click "Sync Data".</p>
        </div>
      `;
    }
  } catch (e) {
    console.error('Failed to load sessions', e);
  }
}

async function loadDrivers(sessionId) {
  if (!sessionId) return;
  elements.driver1.innerHTML = '<option>Loading...</option>';
  elements.driver2.innerHTML = '<option>Loading...</option>';

  try {
    const drivers = await fetchJson(`/api/f1/drivers/${sessionId}`);

    const options = drivers.map(d => `<option value="${d}">${d}</option>`).join('');
    const defaultOption = '<option value="">Select Driver</option>';

    elements.driver1.innerHTML = defaultOption + options;
    elements.driver2.innerHTML = defaultOption + options;
  } catch (e) {
    console.error('Failed to load drivers', e);
    elements.driver1.innerHTML = '<option>Error loading drivers</option>';
    elements.driver2.innerHTML = '<option>Error loading drivers</option>';
  }
}

async function loadSessionAnalysis(sessionName) {
  if (!sessionName) return;
  state.currentSession = sessionName;

  elements.analysisContent.innerHTML = `
    <div class="grid">
      <div class="card full-width">
        <h2>Lap Times Overview</h2>
        <div id="chart-laptimes" class="chart-container"></div>
      </div>
      
      <div class="card full-width">
        <h2>Tyre Strategy</h2>
        <div id="chart-tyres" class="chart-container"></div>
      </div>
    </div>
  `;

  try {
    // Fetch Data
    const [lapTimes, tyreUsage] = await Promise.all([
      fetchJson(`/api/f1/lap-times/${sessionName}`),
      fetchJson(`/api/f1/tyre-usage/${sessionName}`)
    ]);

    // Render Lap Times Chart
    const lapTraces = [];
    Object.values(lapTimes).forEach(driver => {
      lapTraces.push({
        x: driver.laps.map(l => l.lap),
        y: driver.laps.map(l => l.time),
        mode: 'lines+markers',
        name: driver.name,
        line: { color: driver.color || '#ccc' },
        marker: { size: 4 }
      });
    });

    Plotly.newPlot('chart-laptimes', lapTraces, {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { color: '#e0e0e0' },
      xaxis: { title: 'Lap Number', gridcolor: '#333' },
      yaxis: { title: 'Lap Time (s)', gridcolor: '#333' },
      margin: { t: 10, b: 40, l: 60, r: 20 },
      hovermode: 'closest'
    }, { responsive: true });

    // Render Tyre Usage Chart
    const tyreTraces = [];
    Object.values(tyreUsage).forEach(driver => {
      driver.stints.forEach(stint => {
        tyreTraces.push({
          x: [stint.end - stint.start],
          y: [driver.name],
          base: [stint.start],
          orientation: 'h',
          type: 'bar',
          name: stint.compound,
          marker: {
            color: getTyreColor(stint.compound)
          },
          text: stint.compound,
          textposition: 'auto',
          hoverinfo: 'text',
          hovertext: `${driver.name}: ${stint.compound} (Laps ${stint.start}-${stint.end})`
        });
      });
    });

    // Remove duplicate legend entries
    const uniqueTyreTraces = [];
    const seenCompounds = new Set();
    tyreTraces.forEach(t => {
      if (!seenCompounds.has(t.name)) {
        seenCompounds.add(t.name);
        uniqueTyreTraces.push(t);
      } else {
        t.showlegend = false;
        uniqueTyreTraces.push(t);
      }
    });

    Plotly.newPlot('chart-tyres', uniqueTyreTraces, {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { color: '#e0e0e0' },
      xaxis: { title: 'Lap Number', gridcolor: '#333' },
      yaxis: { title: 'Driver', gridcolor: '#333', automargin: true },
      barmode: 'stack',
      margin: { t: 10, b: 40, l: 120, r: 20 }
    }, { responsive: true });

  } catch (e) {
    console.error(e);
    elements.analysisContent.innerHTML += '<div class="error">Failed to load interactive charts.</div>';
  }
}

function getTyreColor(compound) {
  const colors = {
    'SOFT': '#ff3333',
    'MEDIUM': '#ffff33',
    'HARD': '#e0e0e0',
    'INTERMEDIATE': '#33cc33',
    'WET': '#3366ff'
  };
  return colors[compound.toUpperCase()] || '#999';
}

async function runComparison() {
  const session = elements.h2hSession.value;
  const d1 = elements.driver1.value;
  const d2 = elements.driver2.value;

  if (!session || !d1 || !d2) {
    alert('Please select a session and two drivers.');
    return;
  }

  if (d1 === d2) {
    alert('Please select two different drivers.');
    return;
  }

  elements.compareBtn.textContent = 'Comparing...';
  elements.compareBtn.disabled = true;
  elements.h2hContent.innerHTML = '<div class="skeleton" style="height:400px; grid-column: span 2;"></div>';

  try {
    const data = await fetchJson(`/api/f1/comparison/${session}/${d1}/${d2}`);

    elements.h2hContent.innerHTML = `
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Lap Time Comparison: ${d1} vs ${d2}</h2>
        <div id="chart-h2h-laps" class="chart-container"></div>
      </div>
      
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Telemetry Comparison (Fastest Lap)</h2>
        <div id="chart-h2h-telemetry" class="chart-container" style="height: 600px;"></div>
      </div>
    `;

    // Render Lap Comparison
    const lapTraces = [];
    Object.values(data.lap_times).forEach(driver => {
      lapTraces.push({
        x: driver.laps.map(l => l.lap),
        y: driver.laps.map(l => l.time),
        mode: 'lines+markers',
        name: driver.name,
        line: { color: driver.color || '#ccc' }
      });
    });

    Plotly.newPlot('chart-h2h-laps', lapTraces, {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { color: '#e0e0e0' },
      xaxis: { title: 'Lap Number', gridcolor: '#333' },
      yaxis: { title: 'Lap Time (s)', gridcolor: '#333' },
      margin: { t: 10, b: 40, l: 60, r: 20 }
    }, { responsive: true });

    // Render Telemetry Comparison
    const telTraces = [];
    const drivers = [d1, d2];

    // Speed Subplot
    drivers.forEach(d => {
      const t = data.telemetry[d];
      telTraces.push({
        x: t.data.map(p => p.distance),
        y: t.data.map(p => p.speed),
        name: `${d} Speed`,
        xaxis: 'x',
        yaxis: 'y',
        type: 'scatter',
        line: { width: 2 }
      });
    });

    // Throttle Subplot
    drivers.forEach(d => {
      const t = data.telemetry[d];
      telTraces.push({
        x: t.data.map(p => p.distance),
        y: t.data.map(p => p.throttle),
        name: `${d} Throttle`,
        xaxis: 'x',
        yaxis: 'y2',
        type: 'scatter',
        line: { width: 2 }
      });
    });

    // Brake Subplot
    drivers.forEach(d => {
      const t = data.telemetry[d];
      telTraces.push({
        x: t.data.map(p => p.distance),
        y: t.data.map(p => p.brake ? 100 : 0), // Boolean to 0-100
        name: `${d} Brake`,
        xaxis: 'x',
        yaxis: 'y3',
        type: 'scatter',
        fill: 'tozeroy',
        line: { width: 1 }
      });
    });

    const layout = {
      grid: { rows: 3, columns: 1, pattern: 'independent' },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { color: '#e0e0e0' },
      xaxis: { title: 'Distance (m)', gridcolor: '#333' },
      yaxis: { title: 'Speed (km/h)', gridcolor: '#333' },
      yaxis2: { title: 'Throttle (%)', gridcolor: '#333' },
      yaxis3: { title: 'Brake', gridcolor: '#333' },
      height: 600,
      margin: { t: 30, b: 50, l: 60, r: 20 },
      showlegend: true
    };

    Plotly.newPlot('chart-h2h-telemetry', telTraces, layout, { responsive: true });

  } catch (e) {
    console.error(e);
    elements.h2hContent.innerHTML = '<div class="empty-state" style="grid-column: span 2;">Comparison failed. Try different drivers.</div>';
  } finally {
    elements.compareBtn.textContent = 'Compare';
    elements.compareBtn.disabled = false;
  }
}

async function loadSeasonAnalysis() {
  const btn = elements.loadSeasonBtn;
  btn.textContent = 'Analyzing Season...';
  btn.disabled = true;
  elements.seasonContent.innerHTML = '<div class="skeleton" style="height:400px; grid-column: span 2;"></div>';

  try {
    const data = await fetchJson('/api/f1/season-standings-data');

    elements.seasonContent.innerHTML = `
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Driver Championship Progression</h2>
        <div id="chart-season-standings" class="chart-container"></div>
      </div>
    `;

    const traces = [];
    Object.values(data).forEach(driver => {
      traces.push({
        x: driver.rounds,
        y: driver.cumulative_points,
        mode: 'lines+markers',
        name: driver.name,
        line: { color: driver.color || '#ccc' }
      });
    });

    Plotly.newPlot('chart-season-standings', traces, {
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      font: { color: '#e0e0e0' },
      xaxis: { title: 'Round', gridcolor: '#333' },
      yaxis: { title: 'Points', gridcolor: '#333' },
      margin: { t: 10, b: 40, l: 60, r: 20 },
      hovermode: 'x unified'
    }, { responsive: true });

  } catch (e) {
    console.error(e);
    elements.seasonContent.innerHTML = '<div class="empty-state" style="grid-column: span 2;">Season analysis failed. Ensure you have synced data.</div>';
  } finally {
    btn.textContent = 'Load Season Analysis';
    btn.disabled = false;
  }
}

async function loadStandings() {
  showSkeleton(elements.standingsEl, 'post', 5); // Reuse post skeleton for standings rows
  try {
    const data = await fetchJson('/api/f1/standings');
    renderStandings(data);
  } catch (e) {
    elements.standingsEl.innerHTML = '<div class="muted">Failed to load standings.</div>';
  }
}

async function refreshTrends() {
  const btn = elements.refreshBtn;
  const originalText = btn.textContent;
  btn.textContent = 'Loading...';
  btn.disabled = true;

  // Show skeletons
  showSkeleton(elements.topicEl, 'chip', 5);
  showSkeleton(elements.entitiesEl, 'chip', 5);
  showSkeleton(elements.postsEl, 'post', 5);

  try {
    const params = new URLSearchParams({
      subs: elements.subsInput.value,
      t: elements.timeSelect.value,
    });

    if (elements.filterType.value && elements.filterName.value) {
      params.append('filter_type', elements.filterType.value);
      params.append('filter_name', elements.filterName.value);
    }

    const data = await fetchJson(`/api/reddit/top-topic?${params}`);

    renderTrends(data);

    // Auto-load news for first keyword
    if (data.keywords && data.keywords.length > 0) {
      loadNews(data.keywords[0]);
    }
  } catch (e) {
    console.error(e);
    alert('Failed to refresh trends');
    elements.topicEl.innerHTML = '';
    elements.entitiesEl.innerHTML = '';
    elements.postsEl.innerHTML = '';
  } finally {
    btn.textContent = originalText;
    btn.disabled = false;
  }
}

async function loadNews(topic) {
  showSkeleton(elements.newsEl, 'news', 4);
  try {
    const data = await fetchJson(`/api/news?topic=${encodeURIComponent(topic)}`);

    const list = (data.items || []).map(item => `
      <li>
        <div class="post-item">
          <a href="${item.link}" target="_blank" rel="noopener" style="font-weight:600; font-size:15px;">${item.title}</a>
          <div class="post-meta">
            <span>${item.source || 'News'}</span>
            <span>•</span>
            <span>${item.published || ''}</span>
          </div>
        </div>
      </li>
    `).join('');

    elements.newsEl.innerHTML = `<ul>${list}</ul>`;
  } catch (e) {
    elements.newsEl.innerHTML = '<div class="muted">Failed to load news.</div>';
  }
}

// --- Rendering ---

function renderStandings(standings) {
  if (!standings.data || standings.data.length === 0) {
    elements.standingsEl.innerHTML = `<div class="muted">${standings.note || 'Unavailable'}</div>`;
    return;
  }

  const list = standings.data.slice(0, 10).map(row => {
    const driver = row.Driver || {};
    const constructor = (row.Constructors && row.Constructors[0]) ? row.Constructors[0].name : '';
    return `
      <li style="display:flex; justify-content:space-between; align-items:center;">
        <div style="display:flex; flex-direction:column;">
          <span style="font-weight:600; color:var(--text-primary);">${row.position}. ${driver.givenName} ${driver.familyName}</span>
          <span class="muted" style="font-size:12px;">${constructor}</span>
        </div>
        <strong style="font-size:16px; color:var(--accent-color);">${row.points}</strong>
      </li>
    `;
  }).join('');

  elements.standingsEl.innerHTML = `<ul>${list}</ul>`;
}

function renderTrends(data) {
  // Keywords
  elements.topicEl.innerHTML = '';
  const chipContainer = document.createElement('div');
  chipContainer.className = 'chips';
  (data.keywords || []).forEach(k => {
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = k;
    chip.onclick = () => loadNews(k);
    chipContainer.appendChild(chip);
  });
  elements.topicEl.appendChild(chipContainer);

  // Entities
  elements.entitiesEl.innerHTML = '';
  const entContainer = document.createElement('div');
  entContainer.className = 'chips';
  const drivers = data.entities?.drivers || [];
  const teams = data.entities?.teams || [];

  [...drivers, ...teams].forEach(e => {
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = e;
    entContainer.appendChild(chip);
  });

  if (drivers.length === 0 && teams.length === 0) {
    elements.entitiesEl.innerHTML = '<div class="muted">No specific entities detected.</div>';
  } else {
    elements.entitiesEl.appendChild(entContainer);
  }

  // Posts
  const postsHtml = (data.samplePosts || []).map(p => `
    <li>
      <div class="post-item">
        <div class="post-meta">
          <span>r/${p.subreddit}</span>
          <span>•</span>
          <span class="post-score">▲ ${p.score}</span>
        </div>
        <a href="${p.permalink}" target="_blank" rel="noopener" style="font-weight:600; font-size:15px;">${p.title}</a>
      </div>
    </li>
  `).join('');
  elements.postsEl.innerHTML = `<ul>${postsHtml}</ul>`;
}

function formatSessionName(name) {
  return name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
}

window.addEventListener('DOMContentLoaded', init);
