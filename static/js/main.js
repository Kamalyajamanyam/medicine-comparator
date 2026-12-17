/**
 * MedCompare - Modern Healthcare Technology JavaScript Engine
 * Handles medicine search API integration, dynamic rendering, UI states, and modal dialogs.
 */

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const searchForm = document.getElementById('searchForm');
    const searchInput = document.getElementById('searchInput');
    const searchBtn = document.getElementById('searchBtn');
    const clearSearchBtn = document.getElementById('clearSearchBtn');
    
    // Results States & Containers
    const initialState = document.getElementById('initialState');
    const loadingState = document.getElementById('loadingState');
    const emptyState = document.getElementById('emptyState');
    const errorState = document.getElementById('errorState');
    const errorMessageText = document.getElementById('errorMessageText');
    const resultsGrid = document.getElementById('resultsGrid');
    const resultsCountBadge = document.getElementById('resultsCountBadge');
    const resultsCountText = document.getElementById('resultsCountText');
    const resultsSection = document.getElementById('results-section');

    // Mobile Nav & Modal Elements
    const mobileToggle = document.getElementById('mobileToggle');
    const navLinks = document.getElementById('navLinks');
    const medicineModal = document.getElementById('medicineModal');
    const closeModalBtn = document.getElementById('closeModalBtn');

    // Initialize Event Listeners
    setupEventListeners();

    /**
     * Attach all core UI event handlers
     */
    function setupEventListeners() {
        // Form submit search
        if (searchForm) {
            searchForm.addEventListener('submit', (e) => {
                e.preventDefault();
                executeSearch();
            });
        }

        if (searchBtn) {
            searchBtn.addEventListener('click', (e) => {
                e.preventDefault();
                executeSearch();
            });
        }

        // Input clear button visibility & action
        if (searchInput) {
            searchInput.addEventListener('input', () => {
                if (searchInput.value.trim().length > 0) {
                    clearSearchBtn.classList.remove('hidden');
                } else {
                    clearSearchBtn.classList.add('hidden');
                }
            });

            // Enter key trigger
            searchInput.addEventListener('keydown', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    executeSearch();
                }
            });
        }

        if (clearSearchBtn) {
            clearSearchBtn.addEventListener('click', () => {
                searchInput.value = '';
                clearSearchBtn.classList.add('hidden');
                searchInput.focus();
            });
        }

        // Example Links & Quick Chips
        document.querySelectorAll('.example-link, .chip-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const query = btn.getAttribute('data-query');
                if (query) {
                    quickSearch(query);
                }
            });
        });

        // Mobile Nav Toggle
        if (mobileToggle && navLinks) {
            mobileToggle.addEventListener('click', () => {
                navLinks.classList.toggle('active');
            });
        }

        // Modal close button & backdrop click
        if (closeModalBtn) {
            closeModalBtn.addEventListener('click', closeModal);
        }

        if (medicineModal) {
            medicineModal.addEventListener('click', (e) => {
                if (e.target === medicineModal) {
                    closeModal();
                }
            });
        }

        // ESC key to close modal
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && medicineModal && !medicineModal.classList.contains('hidden')) {
                closeModal();
            }
        });
    }

    /**
     * Executes quick search from chips or example links
     * @param {string} queryTerm 
     */
    window.quickSearch = function(queryTerm) {
        if (!searchInput) return;
        searchInput.value = queryTerm;
        if (clearSearchBtn) {
            clearSearchBtn.classList.remove('hidden');
        }
        executeSearch();
    };

    /**
     * Executes API Search call to /api/medicines/search?q=<term>
     */
    async function executeSearch() {
        const query = searchInput.value.trim();

        if (!query) {
            // Focus input if user clicked search without typing
            searchInput.focus();
            return;
        }

        // Show loading UI state
        showState('loading');

        // Smooth scroll to results area
        if (resultsSection) {
            resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }

        try {
            // Call existing Flask API endpoint
            const response = await fetch(`/api/medicines/search?q=${encodeURIComponent(query)}`);
            
            if (!response.ok) {
                // If HTTP status is 400 or 500
                const errorData = await response.json().catch(() => ({}));
                if (response.status === 400) {
                    showError(errorData.error || 'Please enter a valid search term.');
                } else {
                    showError('Medicine search is temporarily unavailable. Please make sure the application server is running and try again.');
                }
                return;
            }

            const data = await response.json();

            // Check if results exist
            if (data.results && data.results.length > 0) {
                renderResults(data.results, data.count);
            } else {
                showState('empty');
            }

        } catch (err) {
            console.error('Fetch error:', err);
            showError('Medicine search is temporarily unavailable. Please make sure the application server is running and try again.');
        }
    }

    /**
     * Renders medicine records array into the DOM
     * @param {Array} medicines 
     * @param {number} count 
     */
    function renderResults(medicines, count) {
        // Update count badge
        if (resultsCountBadge && resultsCountText) {
            resultsCountText.textContent = `Found ${count} ${count === 1 ? 'medicine' : 'medicines'}`;
            resultsCountBadge.classList.remove('hidden');
        }

        // Clear existing grid
        resultsGrid.innerHTML = '';

        // Build medicine cards
        medicines.forEach(med => {
            const card = document.createElement('div');
            card.className = 'medicine-card';

            const brandName = escapeHtml(med.brand_name || 'N/A');
            const genericName = escapeHtml(med.generic_name || 'N/A');
            const activeIngredient = escapeHtml(med.active_ingredient || 'N/A');
            const strength = escapeHtml(med.strength || 'N/A');
            const dosageForm = escapeHtml(med.dosage_form || 'N/A');
            const manufacturer = escapeHtml(med.manufacturer || 'Sample Manufacturer');

            card.innerHTML = `
                <div class="card-top">
                    <span class="card-category-tag">PHARMACEUTICAL RECORD</span>
                    <h3 class="card-brand-name">${brandName}</h3>
                    <p class="card-generic-name">${genericName}</p>

                    <div class="card-spec-group">
                        <span class="spec-label">ACTIVE INGREDIENT</span>
                        <div class="spec-active-ingredient">
                            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                                <circle cx="12" cy="12" r="8"></circle>
                                <line x1="12" y1="8" x2="12" y2="16"></line>
                            </svg>
                            <span>${activeIngredient}</span>
                        </div>
                    </div>

                    <div class="card-badges-row">
                        <span class="badge badge-strength">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3">
                                <circle cx="12" cy="12" r="9"></circle>
                            </svg>
                            ${strength}
                        </span>
                        <span class="badge badge-form">
                            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3">
                                <rect x="4" y="9" width="16" height="6" rx="3"></rect>
                            </svg>
                            ${dosageForm}
                        </span>
                    </div>

                    <div class="card-manufacturer">
                        <span class="spec-label">MANUFACTURER</span>
                        <span class="mfg-name">${manufacturer}</span>
                    </div>
                </div>

                <div class="card-footer-action">
                    <button type="button" class="btn-view-med" data-id="${med.id}">
                        <span>View Medicine Record</span>
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                            <line x1="5" y1="12" x2="19" y2="12"></line>
                            <polyline points="12 5 19 12 12 19"></polyline>
                        </svg>
                    </button>
                </div>
            `;

            // Attach modal view event
            const viewBtn = card.querySelector('.btn-view-med');
            if (viewBtn) {
                viewBtn.addEventListener('click', () => openModal(med));
            }

            resultsGrid.appendChild(card);
        });

        // Show grid
        showState('grid');
    }

    /**
     * Controls visibility of state cards (initial, loading, empty, error, grid)
     * @param {string} activeState 
     */
    function showState(activeState) {
        initialState.classList.add('hidden');
        loadingState.classList.add('hidden');
        emptyState.classList.add('hidden');
        errorState.classList.add('hidden');
        resultsGrid.classList.add('hidden');

        if (activeState !== 'grid' && resultsCountBadge) {
            resultsCountBadge.classList.add('hidden');
        }

        switch (activeState) {
            case 'initial':
                initialState.classList.remove('hidden');
                break;
            case 'loading':
                loadingState.classList.remove('hidden');
                break;
            case 'empty':
                emptyState.classList.remove('hidden');
                break;
            case 'error':
                errorState.classList.remove('hidden');
                break;
            case 'grid':
                resultsGrid.classList.remove('hidden');
                break;
        }
    }

    /**
     * Display error state with custom message
     * @param {string} msg 
     */
    function showError(msg) {
        if (errorMessageText) {
            errorMessageText.textContent = msg;
        }
        showState('error');
    }

    /**
     * Modal dialog view details logic
     * @param {Object} med 
     */
    function openModal(med) {
        if (!medicineModal) return;

        document.getElementById('modalBrandName').textContent = med.brand_name || 'N/A';
        document.getElementById('modalGenericName').textContent = med.generic_name || 'N/A';
        document.getElementById('modalActiveIngredient').textContent = med.active_ingredient || 'N/A';
        document.getElementById('modalStrength').textContent = med.strength || 'N/A';
        document.getElementById('modalDosageForm').textContent = med.dosage_form || 'N/A';
        document.getElementById('modalManufacturer').textContent = med.manufacturer || 'Sample Manufacturer';
        document.getElementById('modalRecordId').textContent = `#${med.id || '1'}`;
        document.getElementById('modalCreatedAt').textContent = med.created_at ? med.created_at.split('T')[0] : '2026-09-29';

        medicineModal.classList.remove('hidden');
        medicineModal.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
    }

    function closeModal() {
        if (!medicineModal) return;
        medicineModal.classList.add('hidden');
        medicineModal.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
    }

    /**
     * Utility HTML sanitizer
     * @param {string} str 
     */
    function escapeHtml(str) {
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#039;');
    }
});
