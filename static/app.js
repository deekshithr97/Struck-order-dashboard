// Global variables
let activeTabId = 'stuck-tab';
let pollIntervalId = null;

// On load
document.addEventListener('DOMContentLoaded', () => {
    fetchDashboardData();
    fetchLogs();
    
    // Set up polling (every 5 seconds) to keep the dashboard live
    pollIntervalId = setInterval(() => {
        fetchDashboardData();
        // If logs tab is active, pull logs too
        if (activeTabId === 'logs-tab') {
            fetchLogs();
        }
    }, 5000);
});

// Toast notification helper
function showToast(title, message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    let iconClass = 'fa-circle-info';
    if (type === 'success') iconClass = 'fa-circle-check';
    if (type === 'error') iconClass = 'fa-circle-xmark';
    
    toast.innerHTML = `
        <i class="fa-solid ${iconClass} toast-icon"></i>
        <div class="toast-details">
            <h4 class="toast-title">${title}</h4>
            <p class="toast-message">${message}</p>
        </div>
        <button class="toast-close" onclick="this.parentElement.remove()">&times;</button>
    `;
    
    container.appendChild(toast);
    
    // Force reflow
    toast.offsetHeight;
    
    // Add show class
    toast.classList.add('show');
    
    // Auto remove
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Fetch dashboard data (ERP/MES counts, tables)
async function fetchDashboardData() {
    try {
        const response = await fetch('/api/dashboard_data');
        if (!response.ok) throw new Error('API returned an error');
        
        const data = await response.json();
        updateStats(data.stats);
        renderStuckOrders(data.erp_orders);
        renderERPOrders(data.erp_orders);
        renderMESOrders(data.mes_orders);
    } catch (error) {
        console.error('Failed to fetch dashboard data:', error);
    }
}

// Fetch integration logs
async function fetchLogs() {
    try {
        const response = await fetch('/api/logs');
        if (!response.ok) throw new Error('Failed to fetch logs');
        
        const logs = await response.json();
        renderLogsTable(logs);
    } catch (error) {
        console.error('Failed to fetch integration logs:', error);
    }
}

// Update stats cards in UI
function updateStats(stats) {
    document.getElementById('stat-total-erp').textContent = stats.total_erp;
    document.getElementById('stat-total-mes').textContent = stats.total_mes;
    
    const failedValue = document.getElementById('stat-failed');
    failedValue.textContent = stats.failed_count;
    
    // Pulse the stuck card if there are failed orders
    const stuckCard = document.getElementById('card-stuck-orders');
    if (stats.failed_count > 0) {
        stuckCard.classList.add('has-failed');
    } else {
        stuckCard.classList.remove('has-failed');
    }
    
    // Success rate
    document.getElementById('stat-success-rate').textContent = `${stats.success_rate}%`;
    
    // Update badge on the Stuck tab
    const badge = document.getElementById('badge-stuck');
    badge.textContent = stats.failed_count;
    if (stats.failed_count > 0) {
        badge.classList.remove('hidden');
    } else {
        badge.classList.add('hidden');
    }
}

// Render Stuck Orders Table
function renderStuckOrders(erpOrders) {
    const tbody = document.querySelector('#stuck-orders-table tbody');
    const noDataMsg = document.getElementById('no-stuck-msg');
    const tableElement = document.getElementById('stuck-orders-table');
    
    const stuckOrders = erpOrders.filter(o => o.integration_status === 'FAILED');
    
    tbody.innerHTML = '';
    
    if (stuckOrders.length === 0) {
        noDataMsg.classList.remove('hidden');
        tableElement.classList.add('hidden');
        return;
    }
    
    noDataMsg.classList.add('hidden');
    tableElement.classList.remove('hidden');
    
    stuckOrders.forEach(order => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${order.order_id}</strong></td>
            <td><code class="text-red">${order.material_code || '[MISSING]'}</code></td>
            <td><span class="${order.quantity <= 0 ? 'text-red font-bold' : ''}">${order.quantity}</span></td>
            <td class="text-red"><i class="fa-solid fa-triangle-exclamation"></i> ${order.last_error || 'Unknown error'}</td>
            <td><small>${formatDateTime(order.last_attempt)}</small></td>
            <td>
                <button class="btn btn-troubleshoot btn-secondary" onclick="openTroubleshootModal(${JSON.stringify(order).replace(/"/g, '&quot;')})">
                    <i class="fa-solid fa-wrench"></i> Troubleshoot
                </button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// Render ERP database view
function renderERPOrders(erpOrders) {
    const tbody = document.querySelector('#erp-orders-table tbody');
    tbody.innerHTML = '';
    
    erpOrders.forEach(order => {
        const statusBadge = getStatusBadge(order.integration_status);
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${order.order_id}</strong></td>
            <td><code>${order.material_code || '-'}</code></td>
            <td>${order.quantity ?? '-'}</td>
            <td><code>${order.erp_status}</code></td>
            <td>${statusBadge}</td>
            <td><small>${formatDateTime(order.erp_created_at)}</small></td>
            <td><small class="text-secondary">${order.description || '-'}</small></td>
        `;
        tbody.appendChild(row);
    });
}

// Render MES database view
function renderMESOrders(mesOrders) {
    const tbody = document.querySelector('#mes-orders-table tbody');
    tbody.innerHTML = '';
    
    if (mesOrders.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center text-secondary" style="padding: 2rem;">
                    <i class="fa-solid fa-industry" style="font-size: 1.5rem; margin-bottom: 0.5rem; display: block;"></i>
                    No orders in MES yet. Run synchronization to transfer released work orders.
                </td>
            </tr>
        `;
        return;
    }
    
    mesOrders.forEach(order => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${order.order_id}</strong></td>
            <td><code>${order.material_code}</code></td>
            <td>${order.quantity}</td>
            <td><span class="badge badge-synced"><i class="fa-solid fa-circle-dot"></i> ${order.status}</span></td>
            <td><small>${formatDateTime(order.received_at)}</small></td>
        `;
        tbody.appendChild(row);
    });
}

// Render Historical Logs
function renderLogsTable(logs) {
    const tbody = document.querySelector('#logs-table tbody');
    tbody.innerHTML = '';
    
    if (logs.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center text-secondary" style="padding: 2rem;">
                    No logs available. Trigger sync to generate audit records.
                </td>
            </tr>
        `;
        return;
    }
    
    logs.forEach(log => {
        const statusBadge = log.status === 'SUCCESS' 
            ? '<span class="badge badge-synced">SUCCESS</span>' 
            : '<span class="badge badge-failed">FAILED</span>';
            
        const detailCell = log.status === 'SUCCESS' 
            ? '<span class="text-green"><i class="fa-solid fa-check"></i> Transfer successful</span>' 
            : `<span class="text-red font-mono" style="font-size: 0.75rem;"><i class="fa-solid fa-bug"></i> ${log.error_message}</span>`;
            
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><small class="text-secondary">#${log.id}</small></td>
            <td><strong>${log.order_id}</strong></td>
            <td>${statusBadge}</td>
            <td>${detailCell}</td>
            <td><small>${formatDateTime(log.timestamp)}</small></td>
        `;
        tbody.appendChild(row);
    });
}

// Helper: Status badge HTML
function getStatusBadge(status) {
    switch (status) {
        case 'SYNCED':
            return '<span class="badge badge-synced"><i class="fa-solid fa-circle-check"></i> Synced</span>';
        case 'FAILED':
            return '<span class="badge badge-failed"><i class="fa-solid fa-circle-xmark"></i> Failed</span>';
        case 'PENDING':
            return '<span class="badge badge-pending"><i class="fa-solid fa-circle-play"></i> Pending</span>';
        case 'DRAFT':
            return '<span class="badge badge-draft"><i class="fa-solid fa-file-pen"></i> Draft</span>';
        default:
            return `<span class="badge badge-draft">${status}</span>`;
    }
}

// Helper: Format ISO datetime
function formatDateTime(dateTimeStr) {
    if (!dateTimeStr) return '-';
    // Handle SQLite format e.g., "2026-05-20 14:55:00"
    const t = dateTimeStr.replace(' ', 'T');
    const date = new Date(t);
    if (isNaN(date.getTime())) return dateTimeStr;
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) + ' ' + date.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

// Switch tabs
function switchTab(tabId) {
    activeTabId = tabId;
    
    // Update tab button active states
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    
    // Find matching button
    const activeBtn = Array.from(document.querySelectorAll('.tab-btn')).find(btn => {
        const onclickAttr = btn.getAttribute('onclick');
        return onclickAttr && onclickAttr.includes(tabId);
    });
    if (activeBtn) activeBtn.classList.add('active');
    
    // Switch panels
    document.querySelectorAll('.tab-pane').forEach(pane => {
        pane.classList.remove('active');
    });
    document.getElementById(tabId).classList.add('active');
    
    // Immediate pull if switching to logs
    if (tabId === 'logs-tab') {
        fetchLogs();
    }
}

// Trigger Manual Sync
async function triggerSyncNow() {
    const btn = document.getElementById('btn-sync-now');
    const text = document.getElementById('sync-btn-text');
    const icon = btn.querySelector('i');
    
    btn.disabled = true;
    text.textContent = 'Syncing...';
    icon.classList.add('spin');
    
    try {
        const response = await fetch('/api/trigger_sync', { method: 'POST' });
        const result = await response.json();
        
        if (response.ok) {
            showToast('Integration Sync Success', result.message, 'success');
        } else {
            showToast('Integration Sync Warning', result.error || 'Issues encountered', 'error');
        }
        
        // Refresh data
        await fetchDashboardData();
        await fetchLogs();
        
    } catch (error) {
        showToast('System Error', 'Could not connect to sync service.', 'error');
    } finally {
        btn.disabled = false;
        text.textContent = 'Sync Now';
        icon.classList.remove('spin');
    }
}

// Error simulator function
async function simulateOrder(type) {
    let orderData = {};
    const randomId = Math.floor(10000 + Math.random() * 90000);
    
    if (type === 'valid') {
        orderData = {
            order_id: `WO-${randomId}`,
            material_code: `MAT-PRD-${Math.floor(100 + Math.random() * 900)}`,
            quantity: Math.floor(100 + Math.random() * 400),
            status: 'RELEASED',
            description: 'Simulated high-priority assembly run'
        };
    } else if (type === 'missing_material') {
        orderData = {
            order_id: `WO-${randomId}`,
            material_code: '', // Empty to fail validation
            quantity: 75,
            status: 'RELEASED',
            description: 'Simulated failure: Operator forgot material code'
        };
    } else if (type === 'invalid_qty') {
        orderData = {
            order_id: `WO-${randomId}`,
            material_code: 'MAT-ERR-QTY',
            quantity: -5, // Invalid qty to fail validation
            status: 'RELEASED',
            description: 'Simulated failure: ERP sent negative batch size'
        };
    }
    
    try {
        const response = await fetch('/api/create_order', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(orderData)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            showToast('Simulation Triggered', `Order ${result.order_id} injected into ERP. Initiating sync...`, 'info');
            // Auto run sync instantly so they see the result immediately!
            setTimeout(triggerSyncNow, 800);
        } else {
            showToast('Simulation Failed', result.error, 'error');
        }
    } catch (e) {
        showToast('System Error', 'Failed to communicate order creation API', 'error');
    }
}

// Handle Manual Form Submission
async function handleCreateOrder(event) {
    event.preventDefault();
    
    const order_id = document.getElementById('form-order-id').value;
    const material_code = document.getElementById('form-material').value;
    const quantity = document.getElementById('form-quantity').value;
    const status = document.getElementById('form-status').value;
    const description = document.getElementById('form-desc').value;
    
    const orderData = { order_id, material_code, quantity, status, description };
    
    try {
        const response = await fetch('/api/create_order', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(orderData)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            showToast('Order Created', `Order ${result.order_id} saved in ERP.`, 'success');
            document.getElementById('create-order-form').reset();
            
            await fetchDashboardData();
            
            // If the user created a RELEASED order, trigger sync immediately!
            if (status === 'RELEASED') {
                setTimeout(triggerSyncNow, 800);
            }
        } else {
            showToast('Creation Failed', result.error, 'error');
        }
    } catch (e) {
        showToast('System Error', 'Failed to communicate order creation API', 'error');
    }
}

// Troubleshoot Modal control
function openTroubleshootModal(order) {
    document.getElementById('modal-title-order-id').textContent = order.order_id;
    document.getElementById('edit-order-id').value = order.order_id;
    document.getElementById('modal-error-message').textContent = order.last_error;
    document.getElementById('modal-desc').textContent = order.description || 'No description available';
    
    document.getElementById('edit-material').value = order.material_code || '';
    document.getElementById('edit-quantity').value = order.quantity <= 0 ? '' : order.quantity;
    
    document.getElementById('troubleshoot-modal').classList.add('active');
}

function closeModal() {
    document.getElementById('troubleshoot-modal').classList.remove('active');
}

// Handle Troubleshooting Save Submission
async function handleEditOrder(event) {
    event.preventDefault();
    
    const order_id = document.getElementById('edit-order-id').value;
    const material_code = document.getElementById('edit-material').value;
    const quantity = document.getElementById('edit-quantity').value;
    const description = document.getElementById('modal-desc').textContent;
    
    const editData = { order_id, material_code, quantity, description };
    
    try {
        const response = await fetch('/api/edit_order', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(editData)
        });
        
        const result = await response.json();
        
        if (response.ok) {
            closeModal();
            showToast('Order Updated', `Order ${order_id} corrected in ERP database. Resolving issue...`, 'success');
            
            await fetchDashboardData();
            // Automatically run sync cycle immediately to verify the fix!
            setTimeout(triggerSyncNow, 800);
        } else {
            showToast('Resolution Failed', result.error, 'error');
        }
    } catch (e) {
        showToast('System Error', 'Failed to communicate order resolution API', 'error');
    }
}
