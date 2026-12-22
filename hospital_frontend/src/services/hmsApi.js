import apiClient from './apiClient';

export const authApi = {
  getPublicConfig: () => apiClient.get('/accounts/public-config/'),
  getMe: () => apiClient.get('/accounts/me/'),
  getMotivationalBanner: () => apiClient.get('/accounts/motivational-banner/'),
  updateMe: (data) => apiClient.patch('/accounts/me/', data),
  login: (data) => apiClient.post('/accounts/login/', data),
  logout: () => apiClient.post('/accounts/logout/'),
  changePassword: (data) => apiClient.post('/accounts/change-password/', data),
  requestOtp: (data) => apiClient.post('/accounts/otp/request/', data),
  verifyOtp: (data) => apiClient.post('/accounts/otp/verify/', data),
  requestPasswordReset: (data) => apiClient.post('/accounts/password-reset/request/', data),
  confirmPasswordReset: (data) => apiClient.post('/accounts/password-reset/confirm/', data),
  verifyEmail: (data) => apiClient.post('/accounts/verify-email/', data),
  getHospitalSettings: () => apiClient.get('/accounts/hospital-settings/'),
  updateHospitalSettings: (data) => apiClient.patch('/accounts/hospital-settings/', data),
  listUsers: (params) => apiClient.get('/accounts/users/', { params }),
  createUser: (data) => apiClient.post('/accounts/users/', data),
  updateUser: (id, data) => apiClient.patch(`/accounts/users/${id}/`, data),
  deactivateUser: (id) => apiClient.post(`/accounts/users/${id}/deactivate/`),
  activateUser: (id) => apiClient.post(`/accounts/users/${id}/activate/`),
  resetUserPassword: (id, new_password) => apiClient.post(`/accounts/users/${id}/reset-password/`, { new_password }),
  deleteUser: (id) => apiClient.delete(`/accounts/users/${id}/`),
  listHR: () => apiClient.get('/accounts/hr-management/'),
  createOrReplaceHR: (data) => apiClient.post('/accounts/hr-management/', data),
  deactivateHR: (id, data) => apiClient.post(`/accounts/hr-management/${id}/deactivate/`, data || {}),
  listAuditLogs: (params) => apiClient.get('/accounts/audit-logs/', { params }),
};

export const hospitalApi = {
  getDashboard: () => apiClient.get('/dashboards/overview/'),

  // Departments & Doctors
  listDepartments: (params) => apiClient.get('/departments/', { params }),
  getDepartment: (id) => apiClient.get(`/departments/${id}/`),
  createDepartment: (data) => apiClient.post('/departments/', data),
  replaceDepartment: (id, data) => apiClient.put(`/departments/${id}/`, data),
  updateDepartment: (id, data) => apiClient.patch(`/departments/${id}/`, data),
  deleteDepartment: (id) => apiClient.delete(`/departments/${id}/`),

  listDoctors: (params) => apiClient.get('/doctors/', { params }),
  createDoctor: (data) => apiClient.post('/doctors/', data),
  updateDoctor: (id, data) => apiClient.patch(`/doctors/${id}/`, data),
  getDoctorSlots: (doctorId, date) => apiClient.get(`/doctors/${doctorId}/available-slots/`, { params: { date } }),
  getDoctorSelf: () => apiClient.get('/doctors/me/'),
  updateDoctorSelf: (data) => apiClient.patch('/doctors/me/', data),
  listDoctorSchedules: (params) => apiClient.get('/doctors/schedules/', { params }),
  createDoctorSchedule: (data) => apiClient.post('/doctors/schedules/', data),
  deleteDoctorSchedule: (id) => apiClient.delete(`/doctors/schedules/${id}/`),
  listDoctorLeaves: (params) => apiClient.get('/doctors/leaves/', { params }),
  createDoctorLeave: (data) => apiClient.post('/doctors/leaves/', data),
  deleteDoctorLeave: (id) => apiClient.delete(`/doctors/leaves/${id}/`),

  // Staff
  listStaff: (params) => apiClient.get('/staff/', { params }),
  createStaff: (data) => apiClient.post('/staff/', data),
  updateStaff: (id, data) => apiClient.patch(`/staff/${id}/`, data),

  // Wards, Rooms, Beds
  listRoomCategories: () => apiClient.get('/wards/categories/'),
  createRoomCategory: (data) => apiClient.post('/wards/categories/', data),
  listWards: (params) => apiClient.get('/wards/', { params }),
  createWard: (data) => apiClient.post('/wards/', data),
  listRooms: (params) => apiClient.get('/wards/rooms/', { params }),
  createRoom: (data) => apiClient.post('/wards/rooms/', data),
  listBeds: (params) => apiClient.get('/wards/beds/', { params }),
  createBed: (data) => apiClient.post('/wards/beds/', data),
  setBedStatus: (id, status) => apiClient.post(`/wards/beds/${id}/set-status/`, { status }),
  getWardAvailability: () => apiClient.get('/wards/availability-summary/'),

  // Patients
  selfRegisterPatient: (data) => apiClient.post('/patients/self-register/', data),
  getPatientSelf: () => apiClient.get('/patients/me/'),
  updatePatientSelf: (data) => apiClient.patch('/patients/me/', data),
  listPatients: (params) => apiClient.get('/patients/', { params }),
  createPatient: (data) => apiClient.post('/patients/', data),
  updatePatient: (id, data) => apiClient.patch(`/patients/${id}/`, data),
  deletePatient: (id) => apiClient.delete(`/patients/${id}/`),
  checkDuplicatePatient: (params) => apiClient.get('/patients/check-duplicate/', { params }),

  // Admissions & Discharges
  listAdmissions: (params) => apiClient.get('/admissions/', { params }),
  createAdmission: (data) => apiClient.post('/admissions/', data),
  dischargeAdmission: (id, data) => apiClient.post(`/admissions/${id}/discharge/`, data),
  prepareDischargeSummary: (id, data) => apiClient.post(`/admissions/${id}/prepare-discharge-summary/`, data),

  // Appointments
  listAppointments: (params) => apiClient.get('/appointments/', { params }),
  createAppointment: (data) => apiClient.post('/appointments/', data),
  confirmAppointment: (id) => apiClient.post(`/appointments/${id}/confirm/`),
  completeAppointment: (id) => apiClient.post(`/appointments/${id}/complete/`),
  markNoShowAppointment: (id) => apiClient.post(`/appointments/${id}/no-show/`),
  cancelAppointment: (id, cancellation_reason) => apiClient.post(`/appointments/${id}/cancel/`, { cancellation_reason }),
  rescheduleAppointment: (id, data) => apiClient.post(`/appointments/${id}/reschedule/`, data),

  // Medical Records & Prescriptions
  listMedicalRecords: (params) => apiClient.get('/medical-records/', { params }),
  getMedicalRecord: (id) => apiClient.get(`/medical-records/${id}/`),
  createMedicalRecord: (data) => apiClient.post('/medical-records/', data),
  updateMedicalRecord: (id, data) => apiClient.patch(`/medical-records/${id}/`, data),
  sendMedicalRecordEmail: (id) => apiClient.post(`/medical-records/${id}/send-email/`),
  listPrescriptions: (params) => apiClient.get('/medical-records/prescriptions/', { params }),
  createPrescription: (data) => apiClient.post('/medical-records/prescriptions/', data),
  sendPrescriptionEmail: (id) => apiClient.post(`/medical-records/prescriptions/${id}/send-email/`),

  // Laboratory
  listLabTests: (params) => apiClient.get('/laboratory/tests/', { params }),
  createLabTest: (data) => apiClient.post('/laboratory/tests/', data),
  listLabRequests: (params) => apiClient.get('/laboratory/requests/', { params }),
  createLabRequest: (data) => apiClient.post('/laboratory/requests/', data),
  assignLabTechnician: (id, technician_id) => apiClient.post(`/laboratory/requests/${id}/assign/`, { technician_id }),
  updateLabStatus: (id, status) => apiClient.post(`/laboratory/requests/${id}/update-status/`, { status }),
  recordLabResult: (id, formData) =>
    apiClient.post(`/laboratory/requests/${id}/record-result/`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  listLabReports: (params) => apiClient.get('/laboratory/reports/', { params }),
  verifyLabReport: (id) => apiClient.post(`/laboratory/reports/${id}/verify/`),
  sendLabReportEmail: (id, data) => apiClient.post(`/laboratory/reports/${id}/send-email/`, data || {}),

  // Pharmacy
  listMedicines: (params) => apiClient.get('/pharmacy/medicines/', { params }),
  createMedicine: (data) => apiClient.post('/pharmacy/medicines/', data),
  updateMedicine: (id, data) => apiClient.patch(`/pharmacy/medicines/${id}/`, data),
  listDispenses: (params) => apiClient.get('/pharmacy/dispenses/', { params }),
  createDispense: (data) => apiClient.post('/pharmacy/dispenses/', data),

  // Billing, Payments & Expenses
  listInvoices: (params) => apiClient.get('/billing/invoices/', { params }),
  createInvoice: (data) => apiClient.post('/billing/invoices/', data),
  addInvoiceItem: (id, data) => apiClient.post(`/billing/invoices/${id}/add-item/`, data),
  applyDiscount: (id, data) => apiClient.post(`/billing/invoices/${id}/apply-discount/`, data),
  sendPaymentReminder: (id) => apiClient.post(`/billing/invoices/${id}/send-reminder/`),
  sendInvoiceEmail: (id) => apiClient.post(`/billing/invoices/${id}/send-bill-email/`),
  listPayments: (params) => apiClient.get('/billing/payments/', { params }),
  recordOfflinePayment: (data) => apiClient.post('/billing/payments/record-offline/', data),
  initiateOnlinePayment: (data) => apiClient.post('/billing/payments/initiate-online/', data),
  demoGatewayAuthorize: (gateway_order_id) =>
    apiClient.post('/billing/payments/demo-gateway-authorize/', { gateway_order_id }),
  verifyOnlinePayment: (data) => apiClient.post('/billing/payments/verify-online/', data),
  refundPayment: (id, data) => apiClient.post(`/billing/payments/${id}/refund/`, data),
  sendPaymentReceiptEmail: (id) => apiClient.post(`/billing/payments/${id}/send-receipt-email/`),
  listExpenses: (params) => apiClient.get('/billing/expenses/', { params }),
  createExpense: (data) => apiClient.post('/billing/expenses/', data),

  // Notifications & Operational Reports
  listEmailNotifications: (params) => apiClient.get('/notifications/emails/', { params }),
  getOperationalReport: (params) => apiClient.get('/reports/operational/', { params }),
};
