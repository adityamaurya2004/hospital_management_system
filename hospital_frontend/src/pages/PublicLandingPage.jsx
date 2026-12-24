import React, { useEffect, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { hospitalApi } from '../services/hmsApi';
import { getLocalTodayIso } from '../utils/formatters';
import { AboutHospitalSection } from './landing/AboutHospitalSection';
import { AppointmentAndContactSection } from './landing/AppointmentAndContactSection';
import { HospitalHero } from './landing/HospitalHero';
import { LandingHeader } from './landing/LandingHeader';
import { SpecialistDirectory } from './landing/SpecialistDirectory';

function getResponseList(response) {
  if (Array.isArray(response.data?.results)) return response.data.results;
  return Array.isArray(response.data) ? response.data : [];
}

export function PublicLandingPage({ onOpenWhatsApp }) {
  const { hospital } = useAuth();
  const [departments, setDepartments] = useState([]);
  const [doctors, setDoctors] = useState([]);
  const [selectedDept, setSelectedDept] = useState('');
  const [selectedDoctor, setSelectedDoctor] = useState('');
  const [selectedDate, setSelectedDate] = useState(() => getLocalTodayIso());
  const [slots, setSlots] = useState([]);
  const [directoryLoading, setDirectoryLoading] = useState(true);
  const [directoryError, setDirectoryError] = useState('');

  useEffect(() => {
    Promise.all([hospitalApi.listDepartments(), hospitalApi.listDoctors()])
      .then(([departmentsResponse, doctorsResponse]) => {
        setDepartments(getResponseList(departmentsResponse));
        setDoctors(getResponseList(doctorsResponse));
        setDirectoryError('');
      })
      .catch(() => setDirectoryError('Unable to load specialists and departments. Please refresh the page.'))
      .finally(() => setDirectoryLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedDoctor || !selectedDate) {
      setSlots([]);
      return;
    }

    hospitalApi
      .getDoctorSlots(selectedDoctor, selectedDate)
      .then((response) => setSlots(response.data.slots || []))
      .catch(() => setSlots([]));
  }, [selectedDoctor, selectedDate]);

  const filteredDoctors = doctors.filter(
    (doctor) => !selectedDept || doctor.department === selectedDept,
  );
  const chosenDeptObj = departments.find((department) => department.id === selectedDept);
  const chosenDocObj = doctors.find((doctor) => doctor.id === selectedDoctor);
  const establishedYear = Number(hospital.established_year) || 2012;
  const yearsOfCare = Math.max(1, new Date().getFullYear() - establishedYear);

  const handleDepartmentChange = (departmentId) => {
    setSelectedDept(departmentId);
    setSelectedDoctor('');
  };

  return (
    <div style={{ minHeight: '100vh' }}>
      <LandingHeader hospital={hospital} />

      <main className="page-content" style={{ maxWidth: 1260 }}>
        <HospitalHero
          hospital={hospital}
          departmentsCount={departments.length}
          doctorsCount={doctors.length}
          establishedYear={establishedYear}
          yearsOfCare={yearsOfCare}
          selectedDate={selectedDate}
          chosenDeptObj={chosenDeptObj}
          chosenDocObj={chosenDocObj}
          onOpenWhatsApp={onOpenWhatsApp}
        />

        <AppointmentAndContactSection
          hospital={hospital}
          departments={departments}
          doctors={filteredDoctors}
          selectedDept={selectedDept}
          selectedDoctor={selectedDoctor}
          selectedDate={selectedDate}
          slots={slots}
          chosenDeptObj={chosenDeptObj}
          chosenDocObj={chosenDocObj}
          onDepartmentChange={handleDepartmentChange}
          onDoctorChange={setSelectedDoctor}
          onDateChange={setSelectedDate}
          onOpenWhatsApp={onOpenWhatsApp}
        />

        <SpecialistDirectory
          doctors={filteredDoctors}
          selectedDate={selectedDate}
          selectedDept={selectedDept}
          chosenDeptObj={chosenDeptObj}
          loading={directoryLoading}
          error={directoryError}
          currencySymbol={hospital.currency_symbol}
          onOpenWhatsApp={onOpenWhatsApp}
        />

        <AboutHospitalSection
          hospital={hospital}
          establishedYear={establishedYear}
          doctorsCount={doctors.length}
        />
      </main>
    </div>
  );
}
