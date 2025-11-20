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
  lightbox: document.getElementById('lightbox'),
  lightboxImg: document.getElementById('lightbox-img'),
  lightboxClose: document.querySelector('.lightbox-close'),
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
  setupLightbox();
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
    });
  });
}

function setupLightbox() {
  // Close on click X
  elements.lightboxClose.addEventListener('click', closeLightbox);

  // Close on click outside
  elements.lightbox.addEventListener('click', (e) => {
    if (e.target === elements.lightbox) {
      closeLightbox();
    }
  });

  // Close on Escape
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && elements.lightbox.classList.contains('active')) {
      closeLightbox();
    }
  });

  // Event delegation for dynamic images
  elements.analysisContent.addEventListener('click', handleImageClick);
  elements.h2hContent.addEventListener('click', handleImageClick);
  elements.seasonContent.addEventListener('click', handleImageClick);
}

function handleImageClick(e) {
  if (e.target.tagName === 'IMG' && e.target.closest('.chart-container')) {
    openLightbox(e.target.src);
  }
}

function openLightbox(src) {
  elements.lightboxImg.src = src;
  elements.lightbox.classList.add('active');
  document.body.style.overflow = 'hidden'; // Prevent scrolling
}

function closeLightbox() {
  elements.lightbox.classList.remove('active');
  document.body.style.overflow = ''; // Restore scrolling
  setTimeout(() => {
    elements.lightboxImg.src = '';
  }, 300);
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

async function loadMetadata() {
  try {
    const r = await fetch('/api/metadata');
    if (!r.ok) throw new Error('Failed to load metadata');
    const meta = await r.json();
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
    const r = await fetch('/api/f1/sessions');
    if (!r.ok) return;
    const sessions = await r.json();
    state.sessions = sessions;

    if (sessions.length > 0) {
      const options = sessions.map(s => `<option value="${s}">${formatSessionName(s)}</option>`).join('');
      elements.sessionSelect.innerHTML = options;
      elements.h2hSession.innerHTML = options;

      // Only load if not already loaded or if current selection is invalid
      if (!state.currentSession || !sessions.includes(state.currentSession)) {
        loadSessionAnalysis(sessions[0]);
        loadDrivers(sessions[0]); // Load drivers for first session
      }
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
    const r = await fetch(`/api/f1/drivers/${sessionId}`);
    const drivers = await r.json();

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
    const r = await fetch(`/api/f1/compare/${session}/${d1}/${d2}`);
    if (!r.ok) throw new Error('Comparison failed');
    const data = await r.json();

    elements.h2hContent.innerHTML = `
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Head-to-Head: ${d1} vs ${d2}</h2>
        <div class="chart-container">
          <img src="${data.head_to_head_url}" alt="Head to Head">
        </div>
      </div>
      
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Telemetry Profile</h2>
        <div class="chart-container">
          <img src="${data.telemetry_url}" alt="Telemetry">
        </div>
      </div>
    `;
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
    const r = await fetch('/api/f1/season-analysis');
    if (!r.ok) throw new Error('Season analysis failed');
    const data = await r.json();

    elements.seasonContent.innerHTML = `
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Driver Standings</h2>
        <div class="chart-container">
          <img src="${data.driver_standings}" alt="Driver Standings">
        </div>
      </div>
      
      <div class="card full-width" style="grid-column: span 2;">
        <h2>Constructor Standings</h2>
        <div class="chart-container">
          <img src="${data.constructor_standings}" alt="Constructor Standings">
        </div>
      </div>
      
      <div class="card">
        <h2>Positions Gained</h2>
        <div class="chart-container">
          <img src="${data.positions_gained}" alt="Positions Gained">
        </div>
      </div>
      
      <div class="card">
        <h2>Reliability</h2>
        <div class="chart-container">
          <img src="${data.reliability}" alt="Reliability">
        </div>
      </div>
    `;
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
    const r = await fetch('/api/f1/standings');
    const data = await r.json();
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

    const r = await fetch(`/api/reddit/top-topic?${params}`);
    const data = await r.json();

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
    const r = await fetch(`/api/news?topic=${encodeURIComponent(topic)}`);
    const data = await r.json();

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

function loadSessionAnalysis(sessionName) {
  if (!sessionName) return;
  state.currentSession = sessionName;

  const baseUrl = `/data/${sessionName}/analysis`;

  elements.analysisContent.innerHTML = `
    <div class="grid">
      <div class="card full-width">
        <h2>Position Changes (Top 10)</h2>
        <div class="chart-container">
          <img src="${baseUrl}/position_changes.png" onerror="this.parentElement.innerHTML='<div class=\'muted\'>Chart not available</div>'" alt="Position Changes">
        </div>
      </div>

      <div class="card">
        <h2>Fastest Laps</h2>
        <div class="chart-container">
          <img src="${baseUrl}/fastest_laps.png" onerror="this.parentElement.innerHTML='<div class=\'muted\'>Chart not available</div>'" alt="Fastest Laps">
        </div>
      </div>
      
      <div class="card">
        <h2>Lap Time Consistency</h2>
        <div class="chart-container">
          <img src="${baseUrl}/lap_time_distribution.png" onerror="this.parentElement.innerHTML='<div class=\'muted\'>Chart not available</div>'" alt="Lap Time Distribution">
        </div>
      </div>
      
      <div class="card">
        <h2>Tyre Usage</h2>
        <div class="chart-container">
          <img src="${baseUrl}/tyre_usage.png" onerror="this.parentElement.innerHTML='<div class=\'muted\'>Chart not available</div>'" alt="Tyre Usage">
        </div>
      </div>
      
      <div class="card">
        <h2>DRS Top Speeds</h2>
        <div class="chart-container">
          <img src="${baseUrl}/drs_top_speed.png" onerror="this.parentElement.innerHTML='<div class=\'muted\'>Chart not available</div>'" alt="DRS Speeds">
        </div>
      </div>
    </div>
  `;
}

function formatSessionName(name) {
  return name.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
}

window.addEventListener('DOMContentLoaded', init);
