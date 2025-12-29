// admin-app.js - standalone admin frontend logic
(function () {
  const tokenKey = 'ohse_token';

  // Utilities
  function getAuthHeader() {
    const token = localStorage.getItem(tokenKey);
    return token ? { 'Authorization': 'Bearer ' + token } : {};
  }

  async function apiCall(path, opts = {}) {
    const headers = opts.headers || {};
    Object.assign(headers, getAuthHeader());
    const res = await fetch(path, Object.assign({}, opts, { headers }));
    if (!res.ok) {
      const txt = await res.text().catch(()=>null);
      let err;
      try { err = JSON.parse(txt); } catch { err = txt || res.statusText; }
      throw new Error(err.detail || err || res.statusText);
    }
    return res;
  }

  function showNotification(msg) {
    // Minimal notification; replace with a toast if you have one.
    console.log('[admin]', msg);
    // keep unobtrusive: no alert here (use console), optionally show small toast later.
  }

  // Auth guard: redirect to login if no token
  function ensureAuth() {
    const token = localStorage.getItem(tokenKey);
    if (!token) {
      // on admin pages, redirect to login at the site root (no /admin/ folder)
      if (!location.pathname.startsWith('/login')) {
        location.href = '/login.html';
      }
      return false;
    }
    return true;
  }

  // Panel switching
  function switchPanel(target) {
    document.querySelectorAll('.panel').forEach(el => el.classList.add('hidden'));
    const panel = document.getElementById('panel-' + target);
    if (panel) panel.classList.remove('hidden');
  }

  // Dashboard stats
  async function loadStats() {
    try {
      const res = await apiCall('/api/incidents');
      const incidents = await res.json();
      const total = incidents.length;
      const open = incidents.filter(i => i.status === 'open').length;
      const progress = incidents.filter(i => i.status === 'in_progress' || i.status === 'progress').length;
      const resolved = incidents.filter(i => i.status === 'resolved' || i.status === 'closed').length;
      document.getElementById('statTotalIncidents').textContent = total;
      document.getElementById('statOpen').textContent = open;
      document.getElementById('statProgress').textContent = progress;
      document.getElementById('statResolved').textContent = resolved;
    } catch (err) {
      console.error('loadStats', err);
    }
  }

  // Modules
  async function loadModules() {
    try {
      const res = await apiCall('/api/modules');
      const modules = await res.json();
      const tbody = document.getElementById('modulesTable');
      tbody.innerHTML = '';
      if (!modules.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="px-3 py-8 text-center text-slate-400">No modules</td></tr>';
        return;
      }
      modules.forEach(m => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td class="px-3 py-2">${m.name || '-'}</td>
          <td class="px-3 py-2">${m.slug || '-'}</td>
          <td class="px-3 py-2">${m.version || '-'}</td>
          <td class="px-3 py-2">${m.uploaded_by || '-'}</td>
          <td class="px-3 py-2 text-right">
            <button data-action="download" data-id="${m.id}" class="px-2 py-1 text-xs border rounded mr-1">Download</button>
            <button data-action="edit" data-id="${m.id}" class="px-2 py-1 text-xs border rounded mr-1">Edit</button>
            <button data-action="files" data-id="${m.id}" class="px-2 py-1 text-xs border rounded mr-1">Files</button>
            <button data-action="delete" data-id="${m.id}" class="px-2 py-1 text-xs bg-red-50 text-red-600 border rounded">Delete</button>
          </td>`;
        tbody.appendChild(tr);
      });
    } catch (err) {
      console.error('loadModules', err);
    }
  }

  async function uploadModule(file) {
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      await apiCall('/api/modules/upload', { method: 'POST', body: fd });
      showNotification('Module uploaded');
      loadModules();
    } catch (err) {
      alert('Upload failed: ' + err.message);
    }
  }

  async function downloadModule(id) {
    try {
      const res = await apiCall(`/api/modules/${id}/download`);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const cd = res.headers.get('content-disposition') || '';
      const match = /filename="?(.+?)"?($|;)/.exec(cd);
      a.download = match ? match[1] : `module_${id}.zip`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      alert('Download failed: ' + err.message);
    }
  }

  async function editModule(id) {
    try {
      const res = await apiCall(`/api/modules/${id}`);
      const mod = await res.json();
      const name = prompt('Name', mod.name) || mod.name;
      const version = prompt('Version', mod.version || '') || mod.version;
      const description = prompt('Description', mod.description || '') || mod.description;
      await apiCall(`/api/modules/${id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, version, description })
      });
      showNotification('Module updated');
      loadModules();
    } catch (err) {
      alert('Update failed: ' + err.message);
    }
  }

  async function listModuleFiles(id) {
    try {
      const res = await apiCall(`/api/modules/${id}/files`);
      const data = await res.json();
      alert('Files:\\n' + (data.files || []).join('\\n'));
    } catch (err) {
      alert('Failed to list files: ' + err.message);
    }
  }

  async function deleteModule(id) {
    if (!confirm('Delete module and files?')) return;
    try {
      await apiCall(`/api/modules/${id}`, { method: 'DELETE' });
      showNotification('Module deleted');
      loadModules();
    } catch (err) {
      alert('Delete failed: ' + err.message);
    }
  }

  // Users
  async function loadUsers() {
    try {
      const res = await apiCall('/api/users');
      const users = await res.json();
      const tbody = document.getElementById('usersTable');
      tbody.innerHTML = '';
      if (!users.length) {
        tbody.innerHTML = '<tr><td colspan="4" class="px-3 py-8 text-center text-slate-400">No users loaded</td></tr>';
        return;
      }
      users.forEach(u => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td class="px-3 py-2">${u.email}</td>
                        <td class="px-3 py-2">${u.full_name || '-'}</td>
                        <td class="px-3 py-2">${u.role || '-'}</td>
                        <td class="px-3 py-2 text-right">
                          <button data-action="promote" data-id="${u.id}" class="px-2 py-1 text-xs border rounded">Toggle Admin</button>
                        </td>`;
        tbody.appendChild(tr);
      });
    } catch (err) {
      console.error('loadUsers', err);
    }
  }

  async function toggleAdmin(userId) {
    try {
      // fetch user
      const r = await apiCall(`/api/users/${userId}`);
      const u = await r.json();
      const newRole = (u.role === 'admin') ? 'user' : 'admin';
      await apiCall(`/api/users/${userId}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role: newRole })
      });
      showNotification('User role updated');
      loadUsers();
    } catch (err) {
      alert('Role update failed: ' + err.message);
    }
  }

  // Incidents
  async function loadIncidents() {
    try {
      const res = await apiCall('/api/incidents');
      const incidents = await res.json();
      const tbody = document.getElementById('incidentsTable');
      tbody.innerHTML = '';
      if (!incidents.length) {
        tbody.innerHTML = '<tr><td colspan="4" class="px-3 py-8 text-center text-slate-400">No incidents</td></tr>';
        return;
      }
      incidents.forEach(i => {
        const tr = document.createElement('tr');
        tr.innerHTML = `<td class="px-3 py-2">${i.title || i.summary || 'Report'}</td>
                        <td class="px-3 py-2">${i.type || '-'}</td>
                        <td class="px-3 py-2">${i.status || '-'}</td>
                        <td class="px-3 py-2 text-right">
                          <button data-action="viewIncident" data-id="${i.id}" class="px-2 py-1 text-xs border rounded">View</button>
                        </td>`;
        tbody.appendChild(tr);
      });
    } catch (err) {
      console.error('loadIncidents', err);
    }
  }

  async function viewIncident(id) {
    try {
      const r = await apiCall(`/api/incidents/${id}`);
      const i = await r.json();
      document.getElementById('incidentModalTitle').textContent = i.title || 'Incident';
      document.getElementById('incidentModalBody').innerHTML = `<pre style="white-space:pre-wrap;">${JSON.stringify(i, null, 2)}</pre>`;
      document.getElementById('incidentModal').classList.remove('hidden');
      document.getElementById('incidentModal').classList.add('flex');
    } catch (err) {
      alert('Failed to load incident: ' + err.message);
    }
  }

  // Event bindings
  function bindEvents() {
    // nav
    document.querySelectorAll('.admin-nav').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const t = e.currentTarget.getAttribute('data-target');
        switchPanel(t);
        if (t === 'dashboard') loadStats();
        if (t === 'modules') loadModules();
        if (t === 'users') loadUsers();
        if (t === 'incidents') loadIncidents();
      });
    });

    document.getElementById('btnRefresh').addEventListener('click', () => {
      const visible = Array.from(document.querySelectorAll('.panel')).find(p => !p.classList.contains('hidden'));
      if (visible) {
        const id = visible.id.replace('panel-','');
        if (id === 'dashboard') loadStats();
        if (id === 'modules') loadModules();
        if (id === 'users') loadUsers();
        if (id === 'incidents') loadIncidents();
      }
    });

    document.getElementById('btnLogout').addEventListener('click', () => {
      localStorage.removeItem(tokenKey);
      // redirect to root login page (no /admin directory)
      location.href = '/login.html';
    });

    // module upload
    document.getElementById('uploadModuleBtn').addEventListener('click', (e) => {
      const f = document.getElementById('moduleFile').files[0];
      uploadModule(f);
    });

    // modules table delegate
    document.getElementById('modulesTable').addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      const action = btn.dataset.action, id = btn.dataset.id;
      if (action === 'download') downloadModule(id);
      if (action === 'edit') editModule(id);
      if (action === 'files') listModuleFiles(id);
      if (action === 'delete') deleteModule(id);
    });

    // users table delegate
    document.getElementById('usersTable').addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      if (btn.dataset.action === 'promote') toggleAdmin(btn.dataset.id);
    });

    // incidents table delegate
    document.getElementById('incidentsTable').addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      if (btn.dataset.action === 'viewIncident') viewIncident(btn.dataset.id);
    });

    // incident modal close
    document.getElementById('incidentModalClose').addEventListener('click', () => {
      document.getElementById('incidentModal').classList.add('hidden');
      document.getElementById('incidentModal').classList.remove('flex');
    });
  }

  // Initialize
  function init() {
    if (!ensureAuth()) return;
    bindEvents();
    // default panel
    switchPanel('dashboard');
    loadStats();
  }

  // Run on load
  window.addEventListener('load', init);

  // Expose for debugging
  window.adminApp = {
    loadModules, loadUsers, loadIncidents, loadStats
  };
})();
