# Stuck Order MES Support Dashboard

This project is a simulation of a manufacturing integration pipeline between an Enterprise Resource Planning (ERP) system and a Manufacturing Execution System (MES), featuring a real-time Support Dashboard to monitor, diagnose, and resolve "stuck" work orders.

---

## 1. Project Overview

In modern manufacturing environments, production plans are generated in an ERP system and must be routed to the Manufacturing Execution System (MES) on the shop floor to be executed. This data flow is often managed by automated integration agents.

However, integrations can fail due to data quality issues, such as:
*   **Missing Material Codes:** Orders without material assignments cannot be routed.
*   **Invalid Quantities:** Zero or negative production quantities violate physical constraints.

When these validation checks fail, the integration agent logs the error and halts the transfer. These are known as **stuck orders**. 

This project provides a **Mock ERP database**, a **Mock MES database**, an **Integration Sync Engine**, and a web-based **Support Dashboard** that allows support engineers to:
1.  Monitor integration health (success rates, pending orders, failures).
2.  Inspect detailed error logs for failed synchronizations.
3.  Directly edit stuck orders to correct validation issues.
4.  Re-trigger the integration engine to process corrected orders.

---

## 2. System Architecture

The project codebase is organized into several key components. Below is a mapping of the logical architecture components to their actual implementation files in the workspace:

| Logical Component (Requested) | Actual File in Codebase | Role / Responsibility |
| :--- | :--- | :--- |
| **`database_setup.py`** & **`seed_data.py`** | [init_db.py](file:///Users/deekshith/Desktop/VS%20Code/stuck_order_dashboard/init_db.py) | Creates the database schemas for both ERP and MES, clears any previous runs, and seeds them with mock initial data (including intentional stuck orders). |
| **`sync_engine.py`** | [sync_orders.py](file:///Users/deekshith/Desktop/VS%20Code/stuck_order_dashboard/sync_orders.py) | The core integration script. It queries released ERP orders, validates them, attempts to insert them into the MES database, and logs the integration outcome (SUCCESS/FAILED) in the ERP log table. Can run in daemon mode (continuous background execution). |
| **`app.py`** | [app.py](file:///Users/deekshith/Desktop/VS%20Code/stuck_order_dashboard/app.py) | The Flask server. It provides API endpoints to read dashboard data, submit order creations/edits, manual sync triggers, and fetches integration logs. It also spawns a daemon thread for background sync (every 60s). |
| **`templates/dashboard.html`** | [templates/index.html](file:///Users/deekshith/Desktop/VS%20Code/stuck_order_dashboard/templates/index.html) | The web dashboard user interface. Styled with modern CSS, it presents high-level stats, order tables side-by-side (ERP vs. MES), integration logs, and modals to create or edit work orders. |
| **`run.sh`** | [run.sh](file:///Users/deekshith/Desktop/VS%20Code/stuck_order_dashboard/run.sh) | Helper startup script that automates virtual environment setup, package installation, database initialization, and launches the Flask server. |

---

## 3. Database Schema

The project uses two separate SQLite databases under the `db/` directory to simulate independent ERP and MES environments:

### Mock ERP Database (`mock_erp.db`)

Contains tables representing business-level production orders and integration logs:
*   **`work_orders`**:
    *   `order_id` (TEXT, PRIMARY KEY) - The unique work order identifier (e.g., `WO-10001`).
    *   `material_code` (TEXT) - The associated material code.
    *   `quantity` (INTEGER) - The number of units to produce.
    *   `status` (TEXT, default `DRAFT`) - The status of the order in the ERP (e.g., `DRAFT`, `RELEASED`).
    *   `created_at` (DATETIME, default current timestamp) - Creation timestamp.
    *   `description` (TEXT) - Explanatory notes.
*   **`integration_logs`**:
    *   `id` (INTEGER, PRIMARY KEY AUTOINCREMENT) - Unique log entry ID.
    *   `order_id` (TEXT) - Foreign key reference to `work_orders.order_id`.
    *   `status` (TEXT) - The outcome of the sync attempt (`SUCCESS` or `FAILED`).
    *   `error_message` (TEXT) - The reason for failure (if status is `FAILED`).
    *   `timestamp` (DATETIME, default current timestamp) - The time of the sync attempt.

### Mock MES Database (`mock_mes.db`)

Contains a single table representing orders successfully received and ready for execution:
*   **`work_orders`**:
    *   `order_id` (TEXT, PRIMARY KEY) - The unique work order identifier.
    *   `material_code` (TEXT, NOT NULL) - Material code (validated, cannot be empty).
    *   `quantity` (INTEGER, NOT NULL, CHECK `quantity > 0`) - Quantity (validated, must be positive).
    *   `status` (TEXT, default `RECEIVED`) - Status in the MES environment.
    *   `received_at` (DATETIME, default current timestamp) - Timestamp when order was synced.

---

## 4. Step-by-Step Execution Guide

Follow these steps to run the project locally on your machine.

### Prerequisites
Make sure you have **Python 3.x** installed. The only required external package is Flask.

### Setup and Running the Dashboard

You can set up and run the entire application using the provided shell script or step-by-step commands:

#### Option A: Running via the automated script (Recommended)
Run the helper script directly in your terminal:
```bash
bash run.sh
```
This script will automatically:
1. Create a Python virtual environment (`venv`) if it doesn't exist.
2. Install Flask inside the virtual environment.
3. Run `init_db.py` to initialize the database and seed the mock data.
4. Start the Flask server on `http://127.0.0.1:5001`.

#### Option B: Running manually step-by-step

If you prefer to run each step manually, run these commands in order:

1.  **Initialize and Seed the Databases**:
    ```bash
    python3 init_db.py
    ```
    *(This combines the setup of schemas and insertion of the initial mock seed data)*

2.  **Verify the Sync Engine in Standalone Mode (Optional)**:
    You can run the sync engine once to see the initial validation results in the terminal:
    ```bash
    python3 sync_orders.py
    ```
    Alternatively, you can start the sync engine in daemon mode to run continuously in the background:
    ```bash
    python3 sync_orders.py --daemon
    ```

3.  **Start the Flask Server**:
    Make sure you have Flask installed (`pip install flask==3.0.3`) and run:
    ```bash
    python3 app.py
    ```
    The server will start running on port `5001`.

4.  **Access the Dashboard**:
    Open your web browser and navigate to:
    ```
    http://127.0.0.1:5001
    ```

---

## 5. How to Test the Dashboard

When you open the dashboard, you will see a unified, premium user interface designed to analyze the integration status.

### Identifying Valid vs. Stuck Orders
*   **Valid Orders (Synced)**:
    *   Orders like `WO-10001` and `WO-10002` have valid material codes and positive quantities.
    *   The sync engine processes them, inserts them into the MES database, and logs a `SUCCESS` status.
    *   On the dashboard, these appear with a **green "Synced" status badge** and are visible in both the ERP and MES tables.
*   **Stuck Orders (Failed)**:
    *   Orders like `WO-10003` (missing material code) and `WO-10004` (negative quantity of `-10`) violate validation constraints.
    *   The sync engine fails to process them, writes a `FAILED` entry to `integration_logs`, and does *not* write to MES.
    *   On the dashboard, these appear in the ERP list with a **red "Failed" status badge**, complete with the exact validation error message (e.g., `Missing Material Code...` or `Invalid Quantity...`). They will *not* appear in the MES table.
*   **Pending Orders**:
    *   Orders that are released but have not yet been evaluated by a sync cycle.
*   **Draft Orders**:
    *   Orders in `DRAFT` status (like `WO-10005`). They are not released yet and will not be picked up by the sync engine.

### Simulating a Resolution Flow:
1.  Locate the stuck order `WO-10003` in the **ERP Work Orders** table.
2.  Click the **Edit/Fix** button on its row.
3.  Enter a valid material code (e.g., `MAT-GAMMA`) and save the changes.
4.  Once saved, the order's status is reset to `RELEASED` in the ERP database.
5.  Click the **Sync Now** button at the top of the page to trigger a manual synchronization cycle (or wait for the 60-second auto-sync daemon to run).
6.  Observe that `WO-10003` transitions to **Synced (Green)** and appears in the **MES Work Orders** table.
