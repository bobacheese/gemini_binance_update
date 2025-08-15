document.addEventListener('DOMContentLoaded', () => {
    // --- Seleksi Elemen DOM ---
    const apiKeyInput = document.getElementById('gemini-api-key');
    const checkApiKeyBtn = document.getElementById('check-api-key-btn');
    const apiKeyStatus = document.getElementById('api-key-status');

    const analyzeBtn = document.getElementById('analyze-btn');
    const statusSection = document.getElementById('status-section');
    const statusMessage = document.getElementById('status-message');

    const signalResultsSection = document.getElementById('signal-results-section');
    const signalCardsContainer = document.getElementById('signal-cards-container');

    const aiAnalysisSection = document.getElementById('ai-analysis-section');
    const aiPairTitle = document.getElementById('ai-pair-title');
    const priceChartCanvas = document.getElementById('price-chart');
    const aiResponseContent = document.getElementById('ai-response-content');

    const backToSignalsBtn = document.getElementById('back-to-signals-btn');
    const repeatAnalysisBtn = document.getElementById('repeat-analysis-btn');

    const mainSections = [
        document.querySelector('.api-key-card'),
        document.querySelector('.control-card')
    ];

    let priceChart = null;
    let topSignalsData = []; // Menyimpan data sinyal untuk digunakan nanti

    // --- Fungsi Pengelola Tampilan (UI) ---
    const showStatus = (message, isError = false) => {
        mainSections.forEach(s => s.classList.add('hidden'));
        signalResultsSection.classList.add('hidden');
        aiAnalysisSection.classList.add('hidden');
        statusSection.classList.remove('hidden');

        const loader = document.querySelector('#status-section .loader');
        if (isError) {
            loader.classList.add('hidden');
            statusMessage.style.color = 'var(--tertiary-color)';
        } else {
            loader.classList.remove('hidden');
            statusMessage.style.color = 'var(--text-light)';
        }
        statusMessage.textContent = message;
    };

    const showMainScreen = () => {
        mainSections.forEach(s => s.classList.remove('hidden'));
        statusSection.classList.add('hidden');
        signalResultsSection.classList.add('hidden');
        aiAnalysisSection.classList.add('hidden');
    };

    const showSignalResults = () => {
        mainSections.forEach(s => s.classList.add('hidden'));
        statusSection.classList.add('hidden');
        aiAnalysisSection.classList.add('hidden');
        signalResultsSection.classList.remove('hidden');
    };

    const showAiAnalysis = () => {
        signalResultsSection.classList.add('hidden');
        statusSection.classList.add('hidden');
        aiAnalysisSection.classList.remove('hidden');
    };

    // --- Event Listeners ---

    // 1. Cek API Key
    checkApiKeyBtn.addEventListener('click', async () => {
        const apiKey = apiKeyInput.value;
        if (!apiKey) {
            apiKeyStatus.textContent = 'API Key tidak boleh kosong.';
            apiKeyStatus.style.color = 'var(--tertiary-color)';
            return;
        }
        apiKeyStatus.textContent = 'Mengecek...';
        apiKeyStatus.style.color = 'var(--text-light)';

        try {
            const response = await fetch('/check_gemini_key', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ apiKey })
            });
            const data = await response.json();
            if (data.valid) {
                apiKeyStatus.textContent = 'API Key Valid!';
                apiKeyStatus.style.color = 'var(--secondary-color)';
                localStorage.setItem('geminiApiKey', apiKey); // Simpan API key
            } else {
                apiKeyStatus.textContent = `Tidak Valid: ${data.error}`;
                apiKeyStatus.style.color = 'var(--tertiary-color)';
            }
        } catch (error) {
            apiKeyStatus.textContent = 'Error saat menghubungi server.';
            apiKeyStatus.style.color = 'var(--tertiary-color)';
        }
    });

    // Muat API key dari local storage jika ada
    if(localStorage.getItem('geminiApiKey')) {
        apiKeyInput.value = localStorage.getItem('geminiApiKey');
    }


    // 2. Tombol Analisa Pasar
    analyzeBtn.addEventListener('click', async () => {
        const apiKey = localStorage.getItem('geminiApiKey');
        if (!apiKey) {
            apiKeyStatus.textContent = 'Silakan masukkan dan validasi API Key Anda terlebih dahulu.';
            apiKeyStatus.style.color = 'var(--tertiary-color)';
            return;
        }

        showStatus('Memulai analisis pasar... Ini bisa memakan waktu beberapa menit.');

        try {
            const response = await fetch('/analyze', { method: 'POST' });
            const data = await response.json();

            if (!response.ok) {
                // Gunakan pesan error dari server jika ada
                const errorMessage = data.error || `Terjadi kesalahan dengan status: ${response.status}`;
                throw new Error(errorMessage);
            }

            topSignalsData = data;
            displaySignalCards(topSignalsData);
            showSignalResults();
        } catch (error) {
            // Tampilkan error di area status
            showStatus(error.message, true);
        }
    });

    // 3. Klik pada Kartu Sinyal (Event Delegation)
    signalCardsContainer.addEventListener('click', async (e) => {
        const card = e.target.closest('.signal-card');
        if (card) {
            const pair = card.dataset.pair;
            const selectedPairData = topSignalsData.find(d => d.pair === pair);
            if (selectedPairData) {
                generateAiAnalysis(selectedPairData);
            }
        }
    });

    // 4. Tombol Navigasi
    backToSignalsBtn.addEventListener('click', showSignalResults);
    repeatAnalysisBtn.addEventListener('click', () => {
        // Berikan konfirmasi karena ini akan memulai ulang proses yang panjang
        if (confirm('Apakah Anda yakin ingin mengulangi seluruh analisis dari awal?')) {
            analyzeBtn.click();
        }
    });


    // --- Fungsi Logika Inti ---

    const displaySignalCards = (signals) => {
        signalCardsContainer.innerHTML = ''; // Kosongkan kontainer
        if (!signals || signals.length === 0) {
            signalCardsContainer.innerHTML = '<p>Tidak ada sinyal kuat yang ditemukan saat ini. Coba lagi nanti.</p>';
            return;
        }

        signals.forEach(signal => {
            const isBuy = signal.decision === 'BELI KUAT';
            const card = document.createElement('div');
            card.className = 'card signal-card';
            card.dataset.pair = signal.pair;
            card.style.borderLeftColor = isBuy ? 'var(--secondary-color)' : 'var(--tertiary-color)';

            card.innerHTML = `
                <div class="signal-card-header">
                    <span class="signal-pair">${signal.pair}</span>
                    <span class="signal-decision ${isBuy ? 'buy' : 'sell'}">${signal.decision}</span>
                </div>
                <div class="signal-price">Harga: ${signal.last_price} USDT</div>
                <div class="signal-strength">Skor Sinyal: ${signal.signal_score}</div>
                <small class="text-center" style="color: var(--primary-color);">Klik untuk analisis AI mendalam</small>
            `;
            signalCardsContainer.appendChild(card);
        });
    };

    const generateAiAnalysis = async (pairData) => {
        showStatus(`Meminta analisis dari Gemini AI untuk ${pairData.pair}...`);
        aiResponseContent.innerHTML = '';
        if(priceChart) priceChart.destroy();

        const apiKey = localStorage.getItem('geminiApiKey');

        try {
            const response = await fetch('/generate_prompt', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ pair_data: pairData, apiKey })
            });

            if (!response.ok) {
                throw new Error(`Error dari server: ${response.statusText}`);
            }

            const result = await response.json();

            if(result.error) {
                 throw new Error(`Error dari AI: ${result.error}`);
            }

            aiPairTitle.textContent = `Analisis AI untuk ${pairData.pair}`;
            aiResponseContent.textContent = result.ai_response;

            renderPriceChart(result.chart_data, result.ai_response);
            showAiAnalysis();

        } catch (error) {
            alert(`Gagal mendapatkan analisis AI: ${error.message}`);
            showSignalResults();
        }
    };

    const renderPriceChart = (chartData, aiResponse) => {
        if (!chartData || chartData.length === 0) return;

        const labels = chartData.map(d => new Date(d.timestamp));
        const data = chartData.map(d => ({
            x: new Date(d.timestamp),
            o: d.open,
            h: d.high,
            l: d.low,
            c: d.close
        }));

        const annotations = parseAnnotationsFromAI(aiResponse, data[data.length-1].c);

        if (priceChart) {
            priceChart.destroy();
        }

        priceChart = new Chart(priceChartCanvas, {
            type: 'bar', // Menggunakan bar untuk candlestick
            data: {
                datasets: [{
                    label: 'Harga',
                    data: data,
                    backgroundColor: (ctx) => {
                        const { o, c } = ctx.raw;
                        return c >= o ? 'rgba(52, 199, 89, 0.8)' : 'rgba(255, 59, 48, 0.8)';
                    },
                    borderColor: (ctx) => {
                         const { o, c } = ctx.raw;
                        return c >= o ? 'rgb(52, 199, 89)' : 'rgb(255, 59, 48)';
                    },
                    borderWidth: 1,
                    barPercentage: 1.0,
                    categoryPercentage: 1.0,
                }]
            },
            options: {
                parsing: {
                    xAxisKey: 'x',
                    yAxisKey: 's', // 's' for stacked bar
                },
                scales: {
                    x: {
                        type: 'time',
                        time: {
                            unit: 'minute'
                        },
                        grid: { display: false }
                    },
                    y: {
                        position: 'right',
                        grid: { color: 'rgba(200, 200, 200, 0.1)' }
                    }
                },
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: (context) => {
                                const d = context.raw;
                                return `O: ${d.o} H: ${d.h} L: ${d.l} C: ${d.c}`;
                            }
                        }
                    },
                    annotation: {
                        annotations: annotations
                    }
                }
            }
        });
    };

    // Fungsi untuk mengekstrak level SL/TP dari teks AI
    const parseAnnotationsFromAI = (text, lastPrice) => {
        const annotations = {};

        // Coba ekstrak Entry
        let match = text.match(/entry\s*[:\w\s]*?(\d+\.?\d+)/i);
        if (match) {
            annotations.entryLine = createAnnotationLine(parseFloat(match[1]), 'Entry', 'rgb(0, 122, 255)');
        } else {
             annotations.entryLine = createAnnotationLine(lastPrice, 'Current Price', 'rgb(128,128,128)', 'dot');
        }

        // Coba ekstrak Stop Loss
        match = text.match(/stop\s*loss\s*[:\w\s]*?(\d+\.?\d+)/i);
        if (match) {
            annotations.slLine = createAnnotationLine(parseFloat(match[1]), 'Stop Loss', 'rgb(255, 59, 48)');
        }

        // Coba ekstrak Take Profit (bisa ada beberapa)
        const tpMatches = text.matchAll(/take\s*profit\s*\d*\s*[:\w\s]*?(\d+\.?\d+)/gi);
        let tpCount = 1;
        for (const tpMatch of tpMatches) {
            annotations[`tpLine${tpCount}`] = createAnnotationLine(parseFloat(tpMatch[1]), `TP ${tpCount}`, 'rgb(52, 199, 89)');
            tpCount++;
        }

        return annotations;
    };

    // Fungsi bantuan untuk membuat objek anotasi Chart.js
    const createAnnotationLine = (value, label, color, borderDash = [6, 6]) => {
        return {
            type: 'line',
            yMin: value,
            yMax: value,
            borderColor: color,
            borderWidth: 2,
            borderDash: borderDash,
            label: {
                content: `${label}: ${value}`,
                enabled: true,
                position: 'end',
                backgroundColor: 'rgba(0,0,0,0.6)',
                color: 'white',
                font: {
                    size: 10
                }
            }
        };
    };
});
