// app.js - OHSE Progressive Web App (Single File, Class-Based)
// Unified app.js: handles normal and admin dashboards and redirects users to the correct dashboard on login.

class OHSEApp {
    constructor() {
        // Base API (can be overridden with window.API_BASE_URL)
        this.apiBase = (window.API_BASE_URL || 'https://ohse-backend-api-ffmg.onrender.com') + '/api';
        this.token = localStorage.getItem('ohse_token');
        this.user = JSON.parse(localStorage.getItem('ohse_user') || '{}');
        this.pendingQueue = JSON.parse(localStorage.getItem('ohse_pending_queue') || '[]');

        this.init();
    }

    init() {
        console.log('OHSEApp init - apiBase=', this.apiBase, 'hasToken=', !!this.token);
        this.registerServiceWorker();
        this.setupOfflineDetection();
        this.setupEventListeners();
        // checkAuth will load profile and possibly redirect
        this.checkAuth();
        // Load content for the current page (if permitted)
        this.loadPageContent();
    }

    registerServiceWorker() {
        if ('serviceWorker' in navigator) {
            navigator.serviceWorker.register('/service-worker.js')
                .then(() => console.log('Service Worker registered'))
                .catch(err => console.log('Service Worker registration failed:', err));
        }
    }

    setupOfflineDetection() {
        const indicator = document.createElement('div');
        indicator.id = 'offlineIndicator';
        indicator.className = 'offline-indicator bg-danger text-white text-center py-2';
        indicator.textContent = 'Offline — Changes will sync when back online';
        indicator.style.display = navigator.onLine ? 'none' : 'block';
        document.body.prepend(indicator);

        window.addEventListener('online', () => {
            indicator.style.display = 'none';
            this.syncPendingQueue();
        });
        window.addEventListener('offline', () => {
            indicator.style.display = 'block';
            this.showNotification('You are offline. Incident reports will be queued.', 'warning');
        });
    }

    setupEventListeners() {
        document.getElementById('loginForm')?.addEventListener('submit', e => this.handleLogin(e));
        document.getElementById('registerForm')?.addEventListener('submit', e => this.handleRegister(e));
        document.getElementById('incidentForm')?.addEventListener('submit', e => this.handleIncidentSubmit(e));
        document.getElementById('quizForm')?.addEventListener('submit', e => this.handleQuizSubmit(e));
        document.getElementById('logoutBtn')?.addEventListener('click', e => this.handleLogout(e));
    }

    async checkAuth() {
        const rawPath = location.pathname || '/';
        const currentRoute = rawPath.replace(/\.html$/, '').replace(/^\/+|\/+$/g, '') || 'index';
        const publicPages = ['index', 'login', 'register', ''];

        if (this.token) {
            try {
                // Refresh profile (will throw if token invalid)
                await this.loadUserProfile();

                // If user navigated to a public page after logging in, send them to their dashboard
                if (publicPages.includes(currentRoute)) {
                    if (this.user?.role === 'admin' || this.user?.role === 'supervisor') {
                        this.navigateTo('admin-dashboard');
                    } else {
                        this.navigateTo('dashboard');
                    }
                }

                // If they're on admin page but not admin, redirect to normal dashboard
                if (currentRoute === 'admin-dashboard' && !(this.user.role === 'admin' || this.user.role === 'supervisor')) {
                    console.warn('Non-admin attempted to access admin dashboard. Redirecting.');
                    this.navigateTo('dashboard');
                }
            } catch (err) {
                console.warn('Auth check failed:', err);
                this.clearAuth();
                if (!publicPages.includes(currentRoute)) this.navigateTo('login');
            }
        } else if (!publicPages.includes(currentRoute)) {
            // Not authenticated and trying to access protected page
            this.navigateTo('login');
        }
    }

    async apiCall(endpoint, options = {}) {
        console.log('API CALL ->', endpoint, options.method || 'GET');
        let response;
        try {
            response = await fetch(`${this.apiBase}${endpoint}`, {
                method: options.method || 'GET',
                headers: {
                    'Content-Type': options.headers?.['Content-Type'] || 'application/json',
                    ...(this.token && { Authorization: `Bearer ${this.token}` }),
                    ...(options.headers || {})
                },
                body: options.body
            });
        } catch (networkErr) {
            console.error('Network error while calling', endpoint, networkErr);
            throw new Error('Network error: ' + (networkErr.message || 'Failed to fetch'));
        }

        if (response.status === 401) {
            console.warn('API returned 401 Unauthorized for', endpoint);
            this.clearAuth();
            this.showNotification('Session expired. Please log in again.', 'warning');
            setTimeout(() => this.navigateTo('login'), 700);
            throw new Error('Unauthorized');
        }

        if (!response.ok) {
            let detail = `Request failed (${response.status})`;
            try {
                const cloned = response.clone();
                const body = await cloned.json();
                detail = body.detail || JSON.stringify(body) || detail;
            } catch {
                try {
                    const txt = await response.clone().text();
                    if (txt) detail = txt;
                } catch {}
            }
            console.warn('API error', endpoint, response.status, detail);
            throw new Error(detail);
        }

        if (response.status === 204) return null;
        try {
            const json = await response.json();
            console.log('API RESPONSE <-', endpoint, json);
            return json;
        } catch {
            return null;
        }
    }

    // LOGIN: use form-encoded (OAuth2PasswordRequestForm)
    async handleLogin(e) {
        e.preventDefault();
        const email = document.getElementById('email')?.value;
        const password = document.getElementById('password')?.value;

        const body = new URLSearchParams();
        body.append('username', email);
        body.append('password', password);

        try {
            const res = await fetch(`${this.apiBase}/auth/login`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: body.toString()
            });
            if (!res.ok) {
                let msg = `Login failed (${res.status})`;
                try { msg = (await res.json()).detail || msg } catch { try { msg = await res.text() } catch {} }
                throw new Error(msg);
            }
            const data = await res.json();
            this.setAuth(data.access_token);

            // Load profile and then redirect based on role
            await this.loadUserProfile();

            this.showNotification('Login successful!', 'success');
            if (this.user?.role === 'admin' || this.user?.role === 'supervisor') {
                this.navigateTo('admin-dashboard');
            } else {
                this.navigateTo('dashboard');
            }
        } catch (err) {
            console.error('Login error:', err);
            this.showNotification(err.message || 'Invalid email or password', 'danger');
        }
    }

    async handleRegister(e) {
        e.preventDefault();
        const email = document.getElementById('email')?.value.trim();
        const password = document.getElementById('password')?.value;
        const confirmPassword = document.getElementById('confirmPassword')?.value;
        const fullName = document.getElementById('fullName')?.value.trim();
        const department = document.getElementById('department')?.value.trim() || null;
        const position = document.getElementById('position')?.value.trim() || null;

        if (!email || !password || !confirmPassword || !fullName) {
            this.showNotification('Required fields missing', 'danger');
            return;
        }
        if (password !== confirmPassword) { this.showNotification('Passwords do not match', 'danger'); return; }
        if (password.length < 8) { this.showNotification('Password must be at least 8 characters', 'danger'); return; }

        const data = { email, password, full_name: fullName, department, position };

        try {
            await this.apiCall('/auth/register', { method: 'POST', body: JSON.stringify(data) });
            this.showNotification('Registration successful! Redirecting to login...', 'success');
            setTimeout(() => this.navigateTo('login'), 1200);
        } catch (err) {
            console.error('Register error:', err);
            this.showNotification(err.message || 'Registration failed', 'danger');
        }
    }

    async handleIncidentSubmit(e) {
        e.preventDefault();
        const form = e.target;
        const data = {
            title: form.title.value,
            description: form.description.value,
            type: form.type.value,
            severity: form.severity.value,
            location: form.location.value,
            latitude: parseFloat(form.latitude.value) || null,
            longitude: parseFloat(form.longitude.value) || null
        };
        const imageFile = form.image?.files?.[0];
        const payload = { ...data };

        if (!navigator.onLine) {
            this.queueForSync('/incidents', 'POST', payload);
            this.showNotification('Offline: Incident queued', 'info');
            form.reset();
            return;
        }

        try {
            if (imageFile) payload.image_path = await this.uploadImage(imageFile);
            await this.apiCall('/incidents', { method: 'POST', body: JSON.stringify(payload) });
            this.showNotification('Incident reported successfully', 'success');
            form.reset();
        } catch (err) {
            console.error('Incident submit error:', err);
            this.showNotification('Failed to report incident', 'danger');
        }
    }

    async uploadImage(file) {
        const formData = new FormData();
        formData.append('file', file);
        const response = await fetch(`${this.apiBase}/uploads/incident-image`, {
            method: 'POST',
            headers: { 'Authorization': `Bearer ${this.token}` },
            body: formData
        });
        if (!response.ok) throw new Error('Image upload failed');
        return (await response.json()).file_path;
    }

    async handleQuizSubmit(e) {
        e.preventDefault();
        const answers = [];
        document.querySelectorAll('.quiz-question').forEach(q => {
            const selected = q.querySelector('input[type="radio"]:checked');
            if (selected) {
                answers.push({ question_id: parseInt(selected.name.split('_')[1]), answer: selected.value });
            }
        });
        const trainingId = new URLSearchParams(window.location.search).get('id');
        if (!trainingId) { this.showNotification('Missing training ID', 'danger'); return; }
        try {
            const result = await this.apiCall(`/training/${trainingId}/submit-quiz`, {
                method: 'POST',
                body: JSON.stringify({ training_id: parseInt(trainingId), answers })
            });
            this.showNotification(`Quiz completed! Score: ${result.score}%`, result.completed ? 'success' : 'warning');
            if (result.completed) this.showCertificate(trainingId, result.score);
        } catch (err) {
            console.error('Quiz submit error:', err);
            this.showNotification('Failed to submit quiz', 'danger');
        }
    }

    showCertificate(trainingId, score) {
        document.getElementById('quizSection')?.classList.add('d-none');
        document.getElementById('certificateSection')?.classList.remove('d-none');
        document.getElementById('quizScore') && (document.getElementById('quizScore').textContent = score.toFixed ? score.toFixed(1) : score);
        const link = document.getElementById('certificateLink');
        if (link) link.href = `${this.apiBase}/training/${trainingId}/certificate`;
    }

    async loadPageContent() {
        const raw = location.pathname || '/';
        const page = raw.replace(/\.html$/, '').replace(/^\/+|\/+$/g, '') || 'index';
        console.log('loadPageContent - page=', page);

        if (page === 'dashboard') {
            await this.loadDashboardIncidents().catch(e => { console.error(e); });
            await this.loadDashboardTraining().catch(e => { console.error(e); });
        } else if (page === 'training') {
            await this.loadTrainingList().catch(e => { console.error(e); });
        } else if (page === 'training-detail') {
            const trainingId = new URLSearchParams(window.location.search).get('id');
            if (trainingId) await this.loadTrainingDetail(trainingId).catch(e => { console.error(e); });
        } else if (page === 'admin-dashboard') {
            // Admin-only content
            await this.loadAdminContent().catch(e => { console.error('Admin load failed', e); this.showNotification('Failed to load admin data', 'danger'); });
        }
    }

    // Normal user dashboard helpers
    async loadDashboardIncidents() {
        const tbody = document.getElementById('recentIncidents');
        if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center">Loading incidents...</td></tr>`;
        try {
            const incidents = await this.apiCall('/incidents?limit=5');
            if (tbody) {
                tbody.innerHTML = (incidents && incidents.length > 0) ? incidents.map(i => `
                    <tr>
                        <td>${i.id || '-'}</td>
                        <td>${i.title}</td>
                        <td>${i.type}</td>
                        <td>${i.severity}</td>
                        <td>${i.status}</td>
                        <td>${i.reported_by || i.reporter || '-'}</td>
                        <td>${formatDateTime(i.created_at)}</td>
                    </tr>
                `).join('') : `<tr><td colspan="7" class="text-center text-muted">No incidents found.</td></tr>`;
            }
        } catch (err) {
            console.error('Load dashboard incidents error:', err);
            if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger">Failed to load incidents</td></tr>`;
        }
    }

    async loadDashboardTraining() {
        const tbody = document.getElementById('trainingProgress');
        if (tbody) tbody.innerHTML = `<tr><td colspan="4" class="text-center">Loading training progress...</td></tr>`;
        try {
            const progress = await this.apiCall('/training/progress');
            if (tbody) {
                tbody.innerHTML = (progress && progress.length > 0) ? progress.map(p => `
                    <tr>
                        <td>${p.training?.title || '-'}</td>
                        <td>${p.completed ? 'Completed' : 'In Progress'}</td>
                        <td>${p.score ? p.score + '%' : '-'}</td>
                        <td>${p.completed_at ? formatDateTime(p.completed_at) : '-'}</td>
                    </tr>
                `).join('') : `<tr><td colspan="4" class="text-center text-muted">No training progress.</td></tr>`;
            }
        } catch (err) {
            console.error('Load dashboard training error:', err);
            if (tbody) tbody.innerHTML = `<tr><td colspan="4" class="text-center text-danger">Failed to load training progress</td></tr>`;
        }
    }

    // Admin helpers (kept in same app.js so we only ship one script)
    async loadAdminContent() {
        await Promise.all([
            this.loadAdminStats(),
            this.loadAdminIncidents(),
            this.loadAdminUsers()
        ]);
    }

    async loadAdminStats() {
        try {
            const stats = await this.apiCall('/incidents/stats/summary');
            document.getElementById('totalIncidents') && (document.getElementById('totalIncidents').textContent = stats.total ?? 0);
            document.getElementById('openIncidents') && (document.getElementById('openIncidents').textContent = stats.open ?? 0);
            document.getElementById('inProgressIncidents') && (document.getElementById('inProgressIncidents').textContent = stats.in_progress ?? 0);
            document.getElementById('resolvedIncidents') && (document.getElementById('resolvedIncidents').textContent = stats.resolved ?? 0);

            const byTypeEl = document.getElementById('incidentsByType');
            const bySeverityEl = document.getElementById('incidentsBySeverity');
            if (byTypeEl) {
                byTypeEl.innerHTML = Object.keys(stats.by_type || {}).length === 0
                    ? '<li class="list-group-item text-muted">No data</li>'
                    : Object.entries(stats.by_type).map(([k,v]) => `<li class="list-group-item d-flex justify-content-between"><span>${k}</span><strong>${v}</strong></li>`).join('');
            }
            if (bySeverityEl) {
                bySeverityEl.innerHTML = Object.keys(stats.by_severity || {}).length === 0
                    ? '<li class="list-group-item text-muted">No data</li>'
                    : Object.entries(stats.by_severity).map(([k,v]) => `<li class="list-group-item d-flex justify-content-between"><span>${k}</span><strong>${v}</strong></li>`).join('');
            }
        } catch (err) {
            console.error('Failed to load admin stats', err);
            document.getElementById('incidentsByType') && (document.getElementById('incidentsByType').innerHTML = '<li class="list-group-item text-danger">Failed to load</li>');
            document.getElementById('incidentsBySeverity') && (document.getElementById('incidentsBySeverity').innerHTML = '<li class="list-group-item text-danger">Failed to load</li>');
        }
    }

    async loadAdminIncidents() {
        const tbody = document.getElementById('incidentsTable');
        if (!tbody) return;
        tbody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-muted">Loading incidents...</td></tr>`;
        try {
            const incidents = await this.apiCall('/incidents?limit=50');
            if (!incidents || incidents.length === 0) {
                tbody.innerHTML = `<tr><td colspan="8" class="text-center py-4 text-muted">No incidents found.</td></tr>`;
                return;
            }
            tbody.innerHTML = incidents.map(i => `
                <tr data-id="${i.id}">
                  <td>${i.id ?? '-'}</td>
                  <td>${i.title ?? '-'}</td>
                  <td>${i.type ?? '-'}</td>
                  <td>${i.severity ?? '-'}</td>
                  <td>${i.status ?? '-'}</td>
                  <td>${i.reported_by || i.reporter || '-'}</td>
                  <td>${i.created_at ? formatDateTime(i.created_at) : '-'}</td>
                  <td><button class="btn btn-sm btn-outline-primary view-incident">View</button></td>
                </tr>
            `).join('');
            // Attach handlers to "View" buttons
            tbody.querySelectorAll('.view-incident').forEach(btn => {
                btn.addEventListener('click', (ev) => {
                    const tr = ev.target.closest('tr');
                    const id = tr?.dataset?.id;
                    if (id) this.showIncidentModal(id);
                });
            });
        } catch (err) {
            console.error('Failed loading admin incidents', err);
            tbody.innerHTML = `<tr><td colspan="8" class="text-center text-danger">Failed to load incidents</td></tr>`;
        }
    }

    async loadAdminUsers() {
        const tbody = document.getElementById('usersTable');
        if (!tbody) return;
        tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">Loading users...</td></tr>`;
        try {
            const users = await this.apiCall('/users');
            if (!users || users.length === 0) {
                tbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No users found.</td></tr>`;
                return;
            }
            tbody.innerHTML = users.map(u => `
                <tr data-id="${u.id}">
                  <td>${u.id}</td>
                  <td>${u.full_name}</td>
                  <td>${u.email}</td>
                  <td>${u.department || '-'}</td>
                  <td>${u.role || 'user'}</td>
                  <td>${u.is_active ? 'Active' : 'Disabled'}</td>
                  <td>
                    <button class="btn btn-sm btn-outline-secondary btn-edit-user">Edit</button>
                    <button class="btn btn-sm btn-outline-danger btn-delete-user">Delete</button>
                  </td>
                </tr>
            `).join('');
            // Basic handlers (placeholders)
            tbody.querySelectorAll('.btn-edit-user').forEach(btn => btn.addEventListener('click', () => alert('Edit user - coming soon')));
            tbody.querySelectorAll('.btn-delete-user').forEach(btn => btn.addEventListener('click', () => alert('Delete user - coming soon')));
        } catch (err) {
            console.error('Failed loading users', err);
            tbody.innerHTML = `<tr><td colspan="7" class="text-center text-danger">Failed to load users</td></tr>`;
        }
    }

    // Show incident details modal (admin)
    async showIncidentModal(id) {
        const modalBody = document.getElementById('incidentModalBody');
        if (modalBody) modalBody.innerHTML = `<div class="loading">Loading...</div>`;
        const modalEl = document.getElementById('incidentModal');
        if (modalEl && window.bootstrap) {
            const bsModal = new bootstrap.Modal(modalEl);
            bsModal.show();
            try {
                const incident = await this.apiCall(`/incidents/${id}`);
                modalBody.innerHTML = `
                    <h5>${incident.title || 'Incident'}</h5>
                    <p><strong>Type:</strong> ${incident.type || '-'}</p>
                    <p><strong>Severity:</strong> ${incident.severity || '-'}</p>
                    <p><strong>Status:</strong> ${incident.status || '-'}</p>
                    <p><strong>Reported by:</strong> ${incident.reported_by || incident.reporter || '-'}</p>
                    <p><strong>Location:</strong> ${incident.location || '-'}</p>
                    <p><strong>Reported at:</strong> ${incident.created_at ? formatDateTime(incident.created_at) : '-'}</p>
                    <hr/>
                    <p>${incident.description || ''}</p>
                    ${incident.image_path ? `<p><a href="${incident.image_path}" target="_blank">View image</a></p>` : ''}
                `;
            } catch (err) {
                console.error('Failed to load incident details', err);
                modalBody.innerHTML = `<div class="text-danger">Failed to load incident details.</div>`;
            }
        }
    }

    setAuth(token) {
        this.token = token;
        localStorage.setItem('ohse_token', token);
    }

    clearAuth() {
        this.token = null;
        this.user = {};
        localStorage.removeItem('ohse_token');
        localStorage.removeItem('ohse_user');
    }

    async loadUserProfile() {
        try {
            this.user = await this.apiCall('/auth/me');
            localStorage.setItem('ohse_user', JSON.stringify(this.user));
            return this.user;
        } catch (err) {
            console.warn('Could not load profile', err);
            this.clearAuth();
            throw err;
        }
    }

    navigateTo(page) {
        if (!page) { window.location.href = '/'; return; }
        let p = String(page).replace(/\.html$/, '');
        if (!p.startsWith('/')) p = '/' + p;
        if (p === '/index') p = '/';
        window.location.href = p;
    }

    showNotification(message, type = 'info') {
        const alert = document.createElement('div');
        // Map types to bootstrap alert classes
        const map = { info: 'info', warning: 'warning', danger: 'danger', error: 'danger', success: 'success' };
        const cls = map[type] || 'info';
        alert.className = `alert alert-${cls} alert-dismissible fade show position-fixed`;
        alert.style.top = '20px';
        alert.style.right = '20px';
        alert.style.zIndex = '1050';
        alert.innerHTML = `${message}<button type="button" class="btn-close" data-bs-dismiss="alert"></button>`;
        document.body.appendChild(alert);
        setTimeout(() => alert.remove(), 5000);
    }

    queueForSync(endpoint, method, data) {
        this.pendingQueue.push({ endpoint, method, data });
        localStorage.setItem('ohse_pending_queue', JSON.stringify(this.pendingQueue));
    }

    async syncPendingQueue() {
        if (this.pendingQueue.length === 0) return;
        const queue = [...this.pendingQueue];
        for (const item of queue) {
            try {
                await this.apiCall(item.endpoint, { method: item.method, body: JSON.stringify(item.data) });
                this.pendingQueue = this.pendingQueue.filter(i => i !== item);
            } catch (err) {
                console.error('Sync failed (will retry later):', err);
                break;
            }
        }
        localStorage.setItem('ohse_pending_queue', JSON.stringify(this.pendingQueue));
    }

    handleLogout(e) {
        e?.preventDefault();
        this.clearAuth();
        this.showNotification('Logged out successfully', 'success');
        this.navigateTo('login');
    }
}

// Utilities
function formatDate(dateString) {
    return dateString ? new Date(dateString).toLocaleDateString() : '-';
}
function formatDateTime(dateString) {
    return dateString ? new Date(dateString).toLocaleString() : '-';
}

document.addEventListener('DOMContentLoaded', () => {
    window.ohseApp = new OHSEApp();
});
