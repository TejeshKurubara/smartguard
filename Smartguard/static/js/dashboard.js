document.addEventListener('DOMContentLoaded', () => {
    // --- Elements ---
    const tableBody = document.getElementById('incident-table-body');
    const statTotal = document.getElementById('stat-total');
    const statHigh = document.getElementById('stat-high');
    const statToday = document.getElementById('stat-today');
    const btnGenerateReport = document.getElementById('generate-report-btn');
    const toastContainer = document.getElementById('toast-container');

    // --- State ---
    let lastHighIncidentIds = new Set();
    
    // --- Utility: Create Severity Badge ---
    const getSeverityBadge = (severity) => {
        const lowerSev = (severity || '').toLowerCase();
        if (lowerSev === 'high') return `<span class="badge badge-high">High</span>`;
        if (lowerSev === 'medium') return `<span class="badge badge-medium">Medium</span>`;
        return `<span class="badge badge-low">${severity || 'Low'}</span>`;
    };

    // --- Utility: Format Time ---
    const formatTime = (timeStr) => {
        try {
            const d = new Date(timeStr);
            if (isNaN(d.getTime())) return timeStr;
            return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        } catch(e) {
            return timeStr;
        }
    };

    // --- Fetch Incidents ---
    const fetchIncidents = async () => {
        try {
            const response = await fetch('/api/incidents');
            if (!response.ok) throw new Error('Network response was not ok');
            const data = await response.json(); // [{id, time, type, severity, zone}]
            
            updateTable(data);
            checkForNewHighIncidents(data);
        } catch (error) {
            console.error('Error fetching incidents:', error);
            if (tableBody.children.length === 1 && tableBody.children[0].classList.contains('loading-cell')) {
                tableBody.innerHTML = `<tr><td colspan="4" class="loading-cell" style="color:var(--color-red)">Failed to load data.</td></tr>`;
            }
        }
    };

    // --- Update Table DOM ---
    const updateTable = (incidents) => {
        if (!incidents || incidents.length === 0) {
            tableBody.innerHTML = `<tr><td colspan="4" class="loading-cell">No incidents recorded.</td></tr>`;
            return;
        }

        const displayIncidents = incidents.slice(0, 50); // Show max 50 for performance

        tableBody.innerHTML = displayIncidents.map(inc => `
            <tr>
                <td>${formatTime(inc.time)}</td>
                <td><strong>${inc.type || 'Unknown'}</strong></td>
                <td>${getSeverityBadge(inc.severity)}</td>
                <td>${inc.zone || '-'}</td>
            </tr>
        `).join('');
    };

    // --- Toast Notification System ---
    const showToast = (title, message) => {
        const toast = document.createElement('div');
        toast.className = 'toast';
        toast.innerHTML = `
            <div class="toast-icon">
                <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>
            </div>
            <div class="toast-content">
                <h4>${title}</h4>
                <p>${message}</p>
            </div>
        `;
        toastContainer.appendChild(toast);

        // Auto remove after 5 seconds
        setTimeout(() => {
            toast.classList.add('fade-out');
            setTimeout(() => toast.remove(), 300); // Wait for animation
        }, 5000);
    };

    // --- Check for New High Severity Incidents ---
    const checkForNewHighIncidents = (incidents) => {
        const currentHighIds = new Set();
        
        incidents.forEach(inc => {
            if (inc.severity && inc.severity.toLowerCase() === 'high') {
                currentHighIds.add(inc.id);
                
                // Trigger toast only if we have already loaded the list at least once
                // and this ID is brand new.
                if (lastHighIncidentIds.size > 0 && !lastHighIncidentIds.has(inc.id)) {
                    showToast('CRITICAL ALERT', `New High Severity Incident: ${inc.type} at ${inc.zone}`);
                }
            }
        });

        lastHighIncidentIds = currentHighIds;
    };

    // --- Fetch Stats ---
    const fetchStats = async () => {
        try {
            const response = await fetch('/api/stats');
            if (!response.ok) throw new Error('Network response was not ok');
            const data = await response.json(); // {total, high, today}
            
            statTotal.textContent = data.total ?? 0;
            statHigh.textContent = data.high ?? 0;
            statToday.textContent = data.today ?? 0;
        } catch (error) {
            console.error('Error fetching stats:', error);
        }
    };

    // --- Generate Report Action ---
    btnGenerateReport.addEventListener('click', async () => {
        btnGenerateReport.disabled = true;
        const originalText = btnGenerateReport.innerHTML;
        btnGenerateReport.innerHTML = `
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="animation: spin 1s linear infinite;">
                <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
                <path d="M12 2a10 10 0 0 1 10 10" stroke-opacity="1"></path>
            </svg>
            Generating...
        `;

        if (!document.getElementById('spinner-style')) {
            const style = document.createElement('style');
            style.id = 'spinner-style';
            style.innerHTML = `@keyframes spin { 100% { transform: rotate(360deg); } }`;
            document.head.appendChild(style);
        }

        try {
            const response = await fetch('/api/report', { method: 'POST' });
            if (!response.ok) throw new Error('Report generation failed');
            
            const data = await response.json();
            if (data.url) {
                window.open(data.url, '_blank');
            } else {
                alert('Report generated, but URL is missing.');
            }
        } catch (error) {
            console.error('Error generating report:', error);
            alert('Failed to generate report. Please try again later.');
        } finally {
            btnGenerateReport.disabled = false;
            btnGenerateReport.innerHTML = originalText;
        }
    });

    // --- Video Upload Action ---
    const btnUploadVideo = document.getElementById('upload-video-btn');
    const inputVideoUpload = document.getElementById('video-upload-input');

    if (btnUploadVideo && inputVideoUpload) {
        btnUploadVideo.addEventListener('click', () => {
            inputVideoUpload.click();
        });

        inputVideoUpload.addEventListener('change', async (e) => {
            if (!e.target.files || e.target.files.length === 0) return;
            
            const file = e.target.files[0];
            const formData = new FormData();
            formData.append('video', file);
            
            const originalText = btnUploadVideo.innerHTML;
            btnUploadVideo.disabled = true;
            btnUploadVideo.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="animation: spin 1s linear infinite;">
                    <circle cx="12" cy="12" r="10" stroke-opacity="0.25"></circle>
                    <path d="M12 2a10 10 0 0 1 10 10" stroke-opacity="1"></path>
                </svg>
                Uploading...
            `;
            
            try {
                const response = await fetch('/api/upload_video', {
                    method: 'POST',
                    body: formData
                });
                
                if (!response.ok) throw new Error('Upload failed');
                
                showToast('Success', 'Video uploaded and detection started.');
                
                // Refresh video feed image
                const feed = document.getElementById('video-feed');
                if (feed) {
                    feed.src = '/video_feed?' + new Date().getTime();
                }
            } catch (error) {
                console.error('Error uploading video:', error);
                showToast('Error', 'Failed to upload video.');
            } finally {
                btnUploadVideo.disabled = false;
                btnUploadVideo.innerHTML = originalText;
                inputVideoUpload.value = ''; // reset
            }
        });
    }

    // --- Initialization & Polling ---
    fetchIncidents();
    fetchStats();

    setInterval(fetchIncidents, 3000); // 3s polling for incidents
    setInterval(fetchStats, 5000);     // 5s polling for stats
});
