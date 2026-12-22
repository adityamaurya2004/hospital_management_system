import React, { useCallback, useEffect, useState } from 'react';
import { Activity, Pill } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, EmployeeGreetingBanner, Modal, StatCard } from '../../components/CommonUI';
import { extractApiError, formatCurrency, formatDateTime } from '../../utils/formatters';

export function PharmacistPortal({ activeTab }) {
  const { user, hospital } = useAuth();
  const { showToast } = useToast();
  const [dash, setDash] = useState({ summary: {} });
  const [medicines, setMedicines] = useState([]);
  const [prescriptions, setPrescriptions] = useState([]);
  const [dispenses, setDispenses] = useState([]);
  const [medForm, setMedForm] = useState({
    code: '',
    name: '',
    generic_name: '',
    category: 'General',
    unit: 'Tablet',
    unit_price: '10.00',
    stock_quantity: 100,
  });
  const [dispensingRx, setDispensingRx] = useState(null);
  const [selMed, setSelMed] = useState('');
  const [selQty, setSelQty] = useState(10);

  const loadAll = useCallback(async () => {
    const [dRes, mRes, rxRes, dispRes] = await Promise.all([
      hospitalApi.getDashboard(),
      hospitalApi.listMedicines(),
      hospitalApi.listPrescriptions(),
      hospitalApi.listDispenses(),
    ]);
    setDash(dRes.data);
    setMedicines(mRes.data.results || mRes.data || []);
    setPrescriptions(rxRes.data.results || rxRes.data || []);
    setDispenses(dispRes.data.results || dispRes.data || []);
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  if (activeTab === 'dashboard') {
    const s = dash.summary || {};
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <EmployeeGreetingBanner
          user={user}
          departmentName="Hospital Pharmacy & Dispensary"
          badgeLabel="Pharmacy Desk"
          subtitle="Manage medicine stock levels and dispense verified prescriptions with atomic inventory & billing synchronization."
        />
        <div className="stats-grid">
          <StatCard label="Active Medicines" value={s.active_medicines ?? 0} icon={Pill} />
          <StatCard label="Low Stock Alerts" value={s.low_stock_medicines ?? 0} icon={Activity} />
          <StatCard label="Dispenses Today" value={s.dispenses_today ?? 0} icon={Pill} />
        </div>
      </div>
    );
  }

  if (activeTab === 'inventory') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div className="card">
          <div className="card-header"><h2 className="card-title">Add Medicine to Inventory</h2></div>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await hospitalApi.createMedicine(medForm);
                showToast('Medicine added.');
                setMedForm({
                  code: '',
                  name: '',
                  generic_name: '',
                  category: 'General',
                  unit: 'Tablet',
                  unit_price: '10.00',
                  stock_quantity: 100,
                });
                loadAll();
              } catch (err) {
                showToast(extractApiError(err), 'error');
              }
            }}
            className="form-grid"
          >
            <div className="form-group"><label className="form-label">Code *</label><input className="input" required value={medForm.code} onChange={(e) => setMedForm({ ...medForm, code: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Name *</label><input className="input" required value={medForm.name} onChange={(e) => setMedForm({ ...medForm, name: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Unit Price</label><input type="number" step="0.01" className="input" required value={medForm.unit_price} onChange={(e) => setMedForm({ ...medForm, unit_price: e.target.value })} /></div>
            <div className="form-group"><label className="form-label">Stock Quantity</label><input type="number" className="input" required value={medForm.stock_quantity} onChange={(e) => setMedForm({ ...medForm, stock_quantity: Number(e.target.value) })} /></div>
            <div className="form-group full"><button type="submit" className="btn btn-primary" style={{ width: 'fit-content' }}>Add Medicine</button></div>
          </form>
        </div>

        <div className="card">
          <div className="card-header"><h2 className="card-title">Pharmacy Stock</h2></div>
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Code</th><th>Name</th><th>Category</th><th>Unit Price</th><th>Stock</th><th>Status</th></tr></thead>
              <tbody>
                {medicines.map((m) => (
                  <tr key={m.id}>
                    <td><strong>{m.code}</strong></td><td>{m.name}</td><td>{m.category}</td>
                    <td>{formatCurrency(m.unit_price, hospital.currency_symbol)}</td><td>{m.stock_quantity}</td>
                    <td><Badge status={m.is_low_stock ? 'RESERVED' : 'AVAILABLE'} label={m.is_low_stock ? 'Low Stock' : 'In Stock'} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      <div className="card">
        <div className="card-header"><h2 className="card-title">Prescriptions Queue</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Rx No</th><th>Patient</th><th>Doctor</th><th>Items</th><th>Action</th></tr></thead>
            <tbody>
              {prescriptions.map((rx) => (
                <tr key={rx.id}>
                  <td><strong>{rx.prescription_number}</strong></td>
                  <td>{rx.patient_name} ({rx.patient_uhid})</td>
                  <td>Dr. {rx.doctor_name}</td>
                  <td>{rx.medicines.map((m) => `${m.medicine_name} x${m.quantity}`).join(', ')}</td>
                  <td>
                    <button type="button" className="btn btn-primary btn-sm" onClick={() => setDispensingRx(rx)}>
                      Dispense
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-header"><h2 className="card-title">Recent Dispenses</h2></div>
        <div className="table-wrap">
          <table className="data-table">
            <thead><tr><th>Dispense No</th><th>Rx No</th><th>Patient</th><th>Total Billed</th><th>Date</th></tr></thead>
            <tbody>
              {dispenses.map((d) => (
                <tr key={d.id}>
                  <td><strong>{d.dispense_number}</strong></td><td>{d.prescription_number}</td><td>{d.patient_name}</td>
                  <td>{formatCurrency(d.total_amount, hospital.currency_symbol)}</td><td>{formatDateTime(d.dispensed_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Modal open={Boolean(dispensingRx)} title="Dispense Prescription" onClose={() => setDispensingRx(null)}>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            try {
              await hospitalApi.createDispense({
                prescription: dispensingRx.id,
                dispense_items: [{ medicine_id: selMed, quantity: Number(selQty) }],
              });
              showToast('Medicines dispensed and billed to patient.');
              setDispensingRx(null);
              loadAll();
            } catch (err) {
              showToast(extractApiError(err), 'error');
            }
          }}
          style={{ display: 'flex', flexDirection: 'column', gap: 14 }}
        >
          <div className="form-group">
            <label className="form-label">Select Stock Medicine *</label>
            <select className="select" required value={selMed} onChange={(e) => setSelMed(e.target.value)}>
              <option value="">Choose Medicine</option>
              {medicines.map((m) => (
                <option key={m.id} value={m.id}>{m.name} ({m.stock_quantity} available)</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Quantity *</label>
            <input type="number" min="1" className="input" required value={selQty} onChange={(e) => setSelQty(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary">Confirm Dispense &amp; Post Charge</button>
        </form>
      </Modal>
    </div>
  );
}
