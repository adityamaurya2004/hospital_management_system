import React from 'react';
import { Download } from 'lucide-react';
import { downloadPrivateFile } from '../../services/apiClient';
import { hospitalApi } from '../../services/hmsApi';
import { Badge, Modal } from '../../components/CommonUI';
import { extractApiError, formatCurrency } from '../../utils/formatters';

export function ReceptionBillingSection({
  hospital,
  patients,
  invoices,
  collectingInv,
  setCollectingInv,
  payForm,
  setPayForm,
  addItemModal,
  setAddItemModal,
  chargeForm,
  setChargeForm,
  newBillModal,
  setNewBillModal,
  newBillForm,
  setNewBillForm,
  onCollectPayment,
  onAddChargeItem,
  onCreatePatientBill,
  showToast,
}) {
  return (
    <div className="card">
      <div className="card-header">
        <div>
          <h2 className="card-title">Billing &amp; Payment Collection Desk</h2>
          <p className="card-subtitle">Create patient bills, collect Cash/UPI/Card payments, add charges, email bills/reminders, and download PDFs</p>
        </div>
        <button type="button" className="btn btn-primary btn-sm" onClick={() => setNewBillModal(true)}>
          + Create Patient Bill
        </button>
      </div>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Invoice No</th>
              <th>Patient (UHID)</th>
              <th>Type</th>
              <th>Total</th>
              <th>Paid</th>
              <th>Balance</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {invoices.map((inv) => (
              <tr key={inv.id}>
                <td><strong>{inv.invoice_number}</strong></td>
                <td>{inv.patient_name} ({inv.patient_uhid})</td>
                <td>{inv.bill_type}</td>
                <td>{formatCurrency(inv.total_amount, hospital.currency_symbol)}</td>
                <td>{formatCurrency(inv.paid_amount, hospital.currency_symbol)}</td>
                <td><strong>{formatCurrency(inv.balance_due, hospital.currency_symbol)}</strong></td>
                <td><Badge status={inv.status} /></td>
                <td>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    <button type="button" className="btn btn-outline btn-sm" onClick={() => downloadPrivateFile(`/billing/invoices/${inv.id}/pdf/`, `${inv.invoice_number}.pdf`)}>
                      <Download size={14} /> PDF
                    </button>
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={async () => {
                        try {
                          const res = await hospitalApi.sendInvoiceEmail(inv.id);
                          showToast(res.data?.detail || 'Bill emailed from server.');
                        } catch (err) {
                          showToast(extractApiError(err, 'Failed to email bill.'), 'error');
                        }
                      }}
                    >
                      Email Bill
                    </button>
                    <button type="button" className="btn btn-outline btn-sm" onClick={() => setAddItemModal(inv)}>
                      + Charge
                    </button>
                    {Number(inv.balance_due) > 0 ? (
                      <>
                        <button
                          type="button"
                          className="btn btn-primary btn-sm"
                          onClick={() => {
                            setCollectingInv(inv);
                            setPayForm({ amount: String(inv.balance_due), payment_method: 'CASH', payment_type: 'FINAL', notes: '' });
                          }}
                        >
                          Collect
                        </button>
                        <button
                          type="button"
                          className="btn btn-outline btn-sm"
                          onClick={async () => {
                            await hospitalApi.sendPaymentReminder(inv.id);
                            showToast('Payment reminder emailed.');
                          }}
                        >
                          Remind
                        </button>
                      </>
                    ) : null}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal open={Boolean(collectingInv)} title="Collect Desk Payment" onClose={() => setCollectingInv(null)}>
        {collectingInv ? (
          <form onSubmit={onCollectPayment} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="alert alert-info">
              Invoice <strong>{collectingInv.invoice_number}</strong> &bull; Balance Due: {formatCurrency(collectingInv.balance_due, hospital.currency_symbol)}
            </div>
            <div className="form-group">
              <label className="form-label">Amount *</label>
              <input type="number" step="0.01" min="1" className="input" required value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">Payment Method</label>
              <select className="select" value={payForm.payment_method} onChange={(e) => setPayForm({ ...payForm, payment_method: e.target.value })}>
                <option value="CASH">Cash</option>
                <option value="UPI">UPI</option>
                <option value="CARD">Debit / Credit Card</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Payment Type</label>
              <select className="select" value={payForm.payment_type} onChange={(e) => setPayForm({ ...payForm, payment_type: e.target.value })}>
                <option value="ADVANCE">Advance Payment</option>
                <option value="PARTIAL">Partial Payment</option>
                <option value="FINAL">Final Settlement</option>
              </select>
            </div>
            <button type="submit" className="btn btn-primary">Record Payment &amp; Email Receipt</button>
          </form>
        ) : null}
      </Modal>

      <Modal open={Boolean(addItemModal)} title="Add Charge to Invoice" onClose={() => setAddItemModal(null)}>
        <form onSubmit={onAddChargeItem} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="form-group">
            <label className="form-label">Charge Type</label>
            <select className="select" value={chargeForm.charge_type} onChange={(e) => setChargeForm({ ...chargeForm, charge_type: e.target.value })}>
              <option value="CONSULTATION">Consultation</option>
              <option value="ADMISSION">Admission</option>
              <option value="ROOM">Room Charge</option>
              <option value="BED">Bed Charge</option>
              <option value="LABORATORY">Laboratory</option>
              <option value="PHARMACY">Pharmacy</option>
              <option value="OTHER">Other Treatment</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label">Description *</label>
            <input className="input" required value={chargeForm.description} onChange={(e) => setChargeForm({ ...chargeForm, description: e.target.value })} />
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Quantity</label>
              <input type="number" step="0.01" min="1" className="input" required value={chargeForm.quantity} onChange={(e) => setChargeForm({ ...chargeForm, quantity: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">Unit Price</label>
              <input type="number" step="0.01" min="0" className="input" required value={chargeForm.unit_price} onChange={(e) => setChargeForm({ ...chargeForm, unit_price: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn btn-primary">Add Charge Item</button>
        </form>
      </Modal>

      <Modal open={newBillModal} title="Create Patient Bill / Invoice" onClose={() => setNewBillModal(false)}>
        <form onSubmit={onCreatePatientBill} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="form-group">
            <label className="form-label">Select Patient *</label>
            <select className="select" required value={newBillForm.patient} onChange={(e) => setNewBillForm({ ...newBillForm, patient: e.target.value })}>
              <option value="">Choose Patient (UHID)</option>
              {patients.map((p) => (
                <option key={p.id} value={p.id}>{p.uhid} | {p.full_name}</option>
              ))}
            </select>
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Bill Type</label>
              <select className="select" value={newBillForm.bill_type} onChange={(e) => setNewBillForm({ ...newBillForm, bill_type: e.target.value })}>
                <option value="GENERAL">General</option>
                <option value="OPD">OPD Consultation</option>
                <option value="IPD">IPD Admission</option>
                <option value="LAB">Laboratory</option>
                <option value="PHARMACY">Pharmacy</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label">Charge Category</label>
              <select className="select" value={newBillForm.charge_type} onChange={(e) => setNewBillForm({ ...newBillForm, charge_type: e.target.value })}>
                <option value="CONSULTATION">Consultation</option>
                <option value="ADMISSION">Admission</option>
                <option value="ROOM">Room Charge</option>
                <option value="BED">Bed Charge</option>
                <option value="LABORATORY">Laboratory</option>
                <option value="PHARMACY">Pharmacy</option>
                <option value="OTHER">Other Treatment</option>
              </select>
            </div>
          </div>
          <div className="form-group">
            <label className="form-label">Description *</label>
            <input className="input" required placeholder="Procedure / Test / Consultation fee" value={newBillForm.description} onChange={(e) => setNewBillForm({ ...newBillForm, description: e.target.value })} />
          </div>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">Quantity</label>
              <input type="number" step="0.01" min="1" className="input" required value={newBillForm.quantity} onChange={(e) => setNewBillForm({ ...newBillForm, quantity: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label">Unit Price ({hospital.currency_symbol}) *</label>
              <input type="number" step="0.01" min="0" className="input" required value={newBillForm.unit_price} onChange={(e) => setNewBillForm({ ...newBillForm, unit_price: e.target.value })} />
            </div>
          </div>
          <button type="submit" className="btn btn-primary">Generate Patient Bill PDF</button>
        </form>
      </Modal>
    </div>
  );
}
