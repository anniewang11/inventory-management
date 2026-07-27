<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ isViewMode ? t('purchaseOrder.viewTitle') : t('purchaseOrder.createTitle') }}</h3>
            <button class="close-button" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="po-item-header">
              <div class="po-item-icon">
                <svg width="48" height="48" viewBox="0 0 48 48" fill="none">
                  <rect x="8" y="12" width="32" height="28" rx="2" stroke="currentColor" stroke-width="2.5"/>
                  <path d="M16 8V16M32 8V16M8 20H40" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/>
                </svg>
              </div>
              <div class="po-item-title-section">
                <h4 class="item-name">{{ translateProductName(backlogItem.item_name) }}</h4>
                <div class="item-sku">SKU: {{ backlogItem.item_sku }}</div>
              </div>
            </div>

            <!-- View mode: read-only details of the existing purchase order -->
            <div v-if="isViewMode && po" class="info-grid">
              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.supplierName') }}</div>
                <div class="info-value">{{ po.supplier_name }}</div>
              </div>

              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                <div class="info-value">{{ po.quantity }}</div>
              </div>

              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.unitCost') }}</div>
                <div class="info-value">{{ currencySymbol }}{{ po.unit_cost.toFixed(2) }}</div>
              </div>

              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.total') }}</div>
                <div class="info-value">{{ currencySymbol }}{{ totalCost.toFixed(2) }}</div>
              </div>

              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.expectedDeliveryDate') }}</div>
                <div class="info-value">{{ formatDate(po.expected_delivery_date) }}</div>
              </div>

              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                <div class="info-value">
                  <span class="badge" :class="getStatusBadgeClass(po.status)">
                    {{ translateStatus(po.status) }}
                  </span>
                </div>
              </div>

              <div class="info-item">
                <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                <div class="info-value">{{ formatDate(po.created_date) }}</div>
              </div>

              <div class="info-item info-item-full" v-if="po.notes">
                <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                <div class="info-value">{{ po.notes }}</div>
              </div>
            </div>

            <!-- Create mode: form to place a new purchase order for this backlog item -->
            <form v-else class="po-form" @submit.prevent="handleSubmit">
              <div class="form-group">
                <label for="po-supplier">{{ t('purchaseOrder.supplierName') }}</label>
                <input
                  id="po-supplier"
                  v-model="form.supplierName"
                  type="text"
                  :placeholder="t('purchaseOrder.supplierNamePlaceholder')"
                  class="po-input"
                  required
                />
              </div>

              <div class="form-row">
                <div class="form-group">
                  <label for="po-quantity">{{ t('purchaseOrder.quantity') }}</label>
                  <input
                    id="po-quantity"
                    v-model.number="form.quantity"
                    type="number"
                    min="1"
                    class="po-input"
                    required
                  />
                </div>

                <div class="form-group">
                  <label for="po-unit-cost">{{ t('purchaseOrder.unitCost') }}</label>
                  <input
                    id="po-unit-cost"
                    v-model.number="form.unitCost"
                    type="number"
                    step="0.01"
                    min="0"
                    class="po-input"
                    required
                  />
                </div>
              </div>

              <div class="form-group">
                <label for="po-delivery-date">{{ t('purchaseOrder.expectedDeliveryDate') }}</label>
                <input
                  id="po-delivery-date"
                  v-model="form.expectedDeliveryDate"
                  type="date"
                  class="po-input"
                  required
                />
              </div>

              <div class="form-group">
                <label for="po-notes">{{ t('purchaseOrder.notes') }}</label>
                <textarea
                  id="po-notes"
                  v-model="form.notes"
                  rows="3"
                  :placeholder="t('purchaseOrder.notesPlaceholder')"
                  class="po-textarea"
                ></textarea>
              </div>

              <div v-if="errorMessage" class="po-error">{{ errorMessage }}</div>
            </form>
          </div>

          <div class="modal-footer">
            <button class="btn-secondary" @click="close">{{ isViewMode ? t('common.close') : t('common.cancel') }}</button>
            <button
              v-if="!isViewMode"
              type="button"
              class="btn-primary"
              :disabled="saving"
              @click="handleSubmit"
            >
              {{ saving ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

export default {
  name: 'PurchaseOrderModal',
  props: {
    isOpen: {
      type: Boolean,
      default: false
    },
    backlogItem: {
      type: Object,
      default: null
    },
    mode: {
      type: String,
      default: 'create'
    }
  },
  emits: ['close', 'po-created'],
  setup(props, { emit }) {
    const { t, currentLocale, currentCurrency, translateProductName } = useI18n()

    const saving = ref(false)
    const errorMessage = ref('')
    const form = ref({
      supplierName: '',
      quantity: 0,
      unitCost: '',
      expectedDeliveryDate: '',
      notes: ''
    })

    const isViewMode = computed(() => props.mode === 'view')
    const po = computed(() => props.backlogItem?.purchase_order || null)
    const totalCost = computed(() => {
      if (!po.value) return 0
      return po.value.quantity * po.value.unit_cost
    })
    const currencySymbol = computed(() => (currentCurrency.value === 'JPY' ? '¥' : '$'))

    // Prefill the create form with the shortfall (needed - available) whenever
    // the modal opens for a new backlog item, so the buyer starts from a sane
    // default quantity instead of a blank/zero field.
    const resetForm = () => {
      const shortfall = props.backlogItem
        ? Math.max(props.backlogItem.quantity_needed - props.backlogItem.quantity_available, 0)
        : 0
      form.value = {
        supplierName: '',
        quantity: shortfall,
        unitCost: '',
        expectedDeliveryDate: '',
        notes: ''
      }
      errorMessage.value = ''
    }

    watch(() => props.isOpen, (open) => {
      if (open && !isViewMode.value) {
        resetForm()
      }
    })

    const close = () => {
      emit('close')
    }

    const handleSubmit = async () => {
      errorMessage.value = ''

      // Client-side guard before hitting the API - mirrors the "required"
      // attributes on the inputs so we never send a request we know is incomplete.
      if (!form.value.supplierName.trim() || !form.value.quantity || !form.value.unitCost || !form.value.expectedDeliveryDate) {
        errorMessage.value = t('purchaseOrder.validationError')
        return
      }

      saving.value = true
      try {
        const created = await api.createPurchaseOrder({
          backlog_item_id: props.backlogItem.id,
          supplier_name: form.value.supplierName.trim(),
          quantity: Number(form.value.quantity),
          unit_cost: Number(form.value.unitCost),
          expected_delivery_date: form.value.expectedDeliveryDate,
          notes: form.value.notes.trim() || null
        })
        emit('po-created', created)
      } catch (err) {
        errorMessage.value = t('purchaseOrder.createError')
        console.error('Failed to create purchase order:', err)
      } finally {
        saving.value = false
      }
    }

    const formatDate = (dateString) => {
      if (!dateString) return 'N/A'
      // Date-only strings ("2026-08-15") parse as UTC midnight, which
      // displays as the previous day in timezones behind UTC — append a
      // local-midnight time so the shown date matches what was entered.
      const isDateOnly = /^\d{4}-\d{2}-\d{2}$/.test(dateString)
      const date = new Date(isDateOnly ? `${dateString}T00:00:00` : dateString)
      if (isNaN(date.getTime())) return 'N/A'
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, {
        year: 'numeric',
        month: 'long',
        day: 'numeric'
      })
    }

    const getStatusBadgeClass = (status) => {
      const normalized = (status || '').toLowerCase()
      if (['delivered', 'received', 'completed'].includes(normalized)) return 'success'
      if (['pending', 'awaiting'].includes(normalized)) return 'warning'
      if (['cancelled', 'canceled', 'rejected'].includes(normalized)) return 'danger'
      return 'info'
    }

    const translateStatus = (status) => {
      const normalized = (status || '').toLowerCase()
      const key = `purchaseOrder.status${normalized.charAt(0).toUpperCase()}${normalized.slice(1)}`
      const translated = t(key)
      // t() returns the key itself when no translation exists - fall back to
      // the raw status text (capitalized) rather than showing a dotted key path
      if (translated === key) {
        return normalized ? normalized.charAt(0).toUpperCase() + normalized.slice(1) : status
      }
      return translated
    }

    return {
      t,
      form,
      saving,
      errorMessage,
      isViewMode,
      po,
      totalCost,
      currencySymbol,
      close,
      handleSubmit,
      formatDate,
      getStatusBadgeClass,
      translateStatus,
      translateProductName
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 700px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.po-item-header {
  display: flex;
  align-items: center;
  gap: 1.25rem;
  padding-bottom: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
  margin-bottom: 1.5rem;
}

.po-item-icon {
  width: 64px;
  height: 64px;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  flex-shrink: 0;
}

.po-item-title-section {
  flex: 1;
  min-width: 0;
}

.item-name {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0 0 0.5rem 0;
}

.item-sku {
  font-size: 0.875rem;
  color: #64748b;
  font-family: 'Monaco', 'Courier New', monospace;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1.5rem;
}

.info-item-full {
  grid-column: 1 / -1;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.info-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
}

.badge {
  padding: 0.25rem 0.625rem;
  border-radius: 4px;
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.025em;
}

.badge.success {
  background: #d1fae5;
  color: #065f46;
}

.badge.warning {
  background: #fed7aa;
  color: #92400e;
}

.badge.danger {
  background: #fecaca;
  color: #991b1b;
}

.badge.info {
  background: #dbeafe;
  color: #1e40af;
}

.po-form {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.form-row {
  display: flex;
  gap: 1.25rem;
}

.form-row .form-group {
  flex: 1;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.form-group label {
  font-size: 0.813rem;
  font-weight: 600;
  color: #475569;
}

.po-input,
.po-textarea {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.938rem;
  font-family: inherit;
  color: #0f172a;
  transition: border-color 0.15s ease;
}

.po-input:focus,
.po-textarea:focus {
  outline: none;
  border-color: #2563eb;
}

.po-textarea {
  resize: vertical;
}

.po-error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
  border-radius: 8px;
  padding: 0.75rem 1rem;
  font-size: 0.875rem;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary {
  padding: 0.625rem 1.25rem;
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  color: #334155;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  padding: 0.625rem 1.25rem;
  background: #2563eb;
  border: 1px solid #2563eb;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  color: white;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
  border-color: #1d4ed8;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
