(function() {
  'use strict';

  // ===== CONSTANTES E CONFIGURAÇÕES =====
  const CHART_CONFIG = {
    theme: {
      text: '#e5e7eb',
      grid: 'rgba(255,255,255,0.06)'
    },
    bar: {
      backgroundColor: 'rgba(16, 185, 129, 0.8)',
      hoverBackgroundColor: 'rgba(16, 185, 129, 1)',
      borderRadius: 6
    },
    line: {
      borderColor: 'rgba(59, 130, 246, 0.8)',
      backgroundColor: 'rgba(59, 130, 246, 0.1)',
      pointBackgroundColor: 'rgba(59, 130, 246, 1)',
      pointHoverBackgroundColor: 'white',
      borderWidth: 3,
      tension: 0.25
    }
  };

  // ===== UTILITÁRIOS =====
  const $ = id => document.getElementById(id);
  const isDefined = val => val !== null && val !== undefined;

  // ===== GRÁFICO PRINCIPAL (TOP 10) =====
  function renderTopChart() {
    const topCtx = $('topChart');
    if (!topCtx || !window.TOTALS) return;

    try {
      const sorted = [...window.TOTALS]
        .sort((a, b) => (b.total || 0) - (a.total || 0))
        .slice(0, 10);

      if (sorted.length === 0) return;

      new Chart(topCtx, {
        type: 'bar',
        data: {
          labels: sorted.map(item => item.name || 'Sem nome'),
          datasets: [{
            label: 'Total no período',
            data: sorted.map(item => item.total || 0),
            backgroundColor: CHART_CONFIG.bar.backgroundColor,
            hoverBackgroundColor: CHART_CONFIG.bar.hoverBackgroundColor,
            borderRadius: CHART_CONFIG.bar.borderRadius
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: 'rgba(11, 18, 32, 0.9)',
              titleColor: '#fff',
              bodyColor: '#e5e7eb',
              borderColor: 'rgba(255,255,255,0.12)',
              borderWidth: 1
            }
          },
          scales: {
            x: {
              ticks: { color: CHART_CONFIG.theme.text, maxRotation: 45, minRotation: 45 },
              grid: { color: CHART_CONFIG.theme.grid, display: true }
            },
            y: {
              ticks: { color: CHART_CONFIG.theme.text },
              grid: { color: CHART_CONFIG.theme.grid },
              beginAtZero: true
            }
          },
          layout: {
            padding: { top: 20, bottom: 20 }
          }
        }
      });
    } catch (error) {
      console.error('Erro ao renderizar gráfico TOP 10:', error);
    }
  }

  // ===== GRÁFICO DE SÉRIES TEMPORAIS =====
  class SeriesChartManager {
    constructor() {
      this.chartInstance = null;
      this.selectEl = $('indicatorSelect');
      this.canvasEl = $('seriesChart');
      this.init();
    }

    init() {
      if (!this.canvasEl || !window.DATES || !window.SERIES) return;

      this.setupEventListeners();
      this.renderInitialChart();
    }

    setupEventListeners() {
      if (this.selectEl) {
        this.selectEl.addEventListener('change', () => {
          this.renderChart(this.selectEl.value);
        });
      }

      // Re-render em caso de redimensionamento da janela
      window.addEventListener('resize', this.debounce(() => {
        if (this.selectEl) {
          this.renderChart(this.selectEl.value);
        }
      }, 250));
    }

    renderInitialChart() {
      const initialValue = this.selectEl ? this.selectEl.value : null;
      if (initialValue) {
        this.renderChart(initialValue);
      }
    }

    buildSeriesData(indicatorId) {
      const seriesMap = window.SERIES[String(indicatorId)] || {};
      return window.DATES.map(date => seriesMap[date] || 0);
    }

    getSelectedLabel() {
      if (!this.selectEl || !this.selectEl.options) return 'Indicador';
      const selectedIndex = this.selectEl.selectedIndex;
      return selectedIndex >= 0 
        ? this.selectEl.options[selectedIndex].text 
        : 'Indicador';
    }

    renderChart(indicatorId) {
      if (!indicatorId || !this.canvasEl) return;

      try {
        const data = this.buildSeriesData(indicatorId);
        const label = this.getSelectedLabel();

        if (this.chartInstance) {
          this.chartInstance.destroy();
        }

        this.chartInstance = new Chart(this.canvasEl, {
          type: 'line',
          data: {
            labels: window.DATES,
            datasets: [{
              label,
              data,
              ...CHART_CONFIG.line,
              fill: data.some(v => v > 0) // Só preenche se houver dados
            }]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: {
                labels: { color: CHART_CONFIG.theme.text }
              },
              tooltip: {
                mode: 'index',
                intersect: false,
                backgroundColor: 'rgba(11, 18, 32, 0.9)',
                titleColor: '#fff',
                bodyColor: '#e5e7eb'
              }
            },
            scales: {
              x: {
                ticks: { 
                  color: CHART_CONFIG.theme.text,
                  maxTicksLimit: 10,
                  maxRotation: 45,
                  minRotation: 45
                },
                grid: { color: CHART_CONFIG.theme.grid }
              },
              y: {
                ticks: { color: CHART_CONFIG.theme.text },
                grid: { color: CHART_CONFIG.theme.grid },
                beginAtZero: true
              }
            },
            interaction: {
              mode: 'nearest',
              axis: 'x',
              intersect: false
            },
            elements: {
              point: {
                radius: 3,
                hoverRadius: 6
              }
            }
          }
        });
      } catch (error) {
        console.error('Erro ao renderizar gráfico de série:', error);
      }
    }

    // Utilitário para debounce
    debounce(func, wait) {
      let timeout;
      return function executedFunction(...args) {
        const later = () => {
          clearTimeout(timeout);
          func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
      };
    }
  }

  // ===== INICIALIZAÇÃO =====
  function init() {
    // Verifica dependências críticas
    if (typeof Chart === 'undefined') {
      console.error('Chart.js não está carregado');
      return;
    }

    // Renderiza gráfico TOP 10
    renderTopChart();

    // Inicializa gerenciador de gráfico de séries
    new SeriesChartManager();

    // Feedback visual para o usuário
    console.log('✓ Gráficos inicializados com sucesso');
  }

  // Aguarda o DOM estar pronto
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();