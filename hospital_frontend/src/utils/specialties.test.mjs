import test from 'node:test';
import assert from 'node:assert/strict';
import { classifyDoctorSpecialty } from './specialtiesLogic.js';

test('maps Dentist, Neurologist, Orthopedic and other specialties accurately', () => {
  assert.equal(classifyDoctorSpecialty('Dental & Maxillofacial Surgery (Dentist)', 'Dentistry').key, 'DENTIST');
  assert.equal(classifyDoctorSpecialty('Neurology & Spine (Neurologist)', 'Neurology').key, 'NEUROLOGIST');
  assert.equal(classifyDoctorSpecialty('Orthopedic & Bone Surgery', 'Orthopedics').key, 'ORTHOPEDIC');
  assert.equal(classifyDoctorSpecialty('Interventional Cardiology', 'Cardiology').key, 'CARDIOLOGY');
  assert.equal(classifyDoctorSpecialty('Pediatric & Neonatology', 'Pediatrics').key, 'PEDIATRICS');
  assert.equal(classifyDoctorSpecialty('Ophthalmology', 'Eye Care').key, 'OPHTHALMOLOGY');
});
