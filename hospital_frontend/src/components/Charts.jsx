import React from 'react';
import {
  ArcElement,
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js';
import { Bar, Doughnut } from 'react-chartjs-2';

ChartJS.register(CategoryScale, LinearScale, BarElement, PointElement, LineElement, ArcElement, Tooltip, Legend);

export function FinanceChart({ series = [], includeExpenses = false, currency = 'Rs.' }) {
  const labels = series.map((item) => item.month);
  const datasets = [
    {
      label: `Income (${currency})`,
      data: series.map((item) => item.income || 0),
      backgroundColor: '#0f766e',
      borderRadius: 6,
    },
  ];
  if (includeExpenses) {
    datasets.push({
      label: `Expenses (${currency})`,
      data: series.map((item) => item.expenses || 0),
      backgroundColor: '#f59e0b',
      borderRadius: 6,
    });
  }

  return (
    <div className="chart-box">
      <Bar
        data={{ labels, datasets }}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom' } },
          scales: { y: { beginAtZero: true } },
        }}
      />
    </div>
  );
}

export function BedOccupancyChart({ beds = {} }) {
  return (
    <div className="chart-box">
      <Doughnut
        data={{
          labels: ['Available', 'Occupied', 'Reserved', 'Maintenance'],
          datasets: [
            {
              data: [
                beds.available || 0,
                beds.occupied || 0,
                beds.reserved || 0,
                beds.maintenance || 0,
              ],
              backgroundColor: ['#059669', '#dc2626', '#d97706', '#64748b'],
              borderWidth: 2,
            },
          ],
        }}
        options={{
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: 'bottom' } },
        }}
      />
    </div>
  );
}
