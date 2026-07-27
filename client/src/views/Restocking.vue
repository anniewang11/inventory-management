<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budget') }}</h3>
          <span class="budget-value">{{ formatCurrencyWithDecimals(budget, currentCurrency, 2) }}</span>
        </div>
        <input
          type="range"
          min="0"
          max="5000"
          step="50"
          v-model.number="budget"
          class="budget-slider"
        />
      </div>

      <div class="stats-grid">
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.plannedSpend') }}</div>
          <div class="stat-value">{{ formatCurrencyWithDecimals(recommendation.total_cost, currentCurrency, 2) }}</div>
        </div>
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.remainingBudget') }}</div>
          <div class="stat-value">{{ formatCurrencyWithDecimals(recommendation.remaining_budget, currentCurrency, 2) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.itemsToRestock') }}</div>
          <div class="stat-value">{{ recommendation.items.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendations') }} ({{ recommendation.items.length }})</h3>
        </div>

        <div v-if="recommendation.items.length === 0" class="empty-state">
          {{ t('restocking.noAffordableItems') }}
        </div>
        <template v-else>
          <div class="table-container">
            <table>
              <thead>
                <tr>
                  <th>{{ t('restocking.table.sku') }}</th>
                  <th>{{ t('restocking.table.itemName') }}</th>
                  <th>{{ t('restocking.table.trend') }}</th>
                  <th>{{ t('restocking.table.shortfall') }}</th>
                  <th>{{ t('restocking.table.unitCost') }}</th>
                  <th>{{ t('restocking.table.quantity') }}</th>
                  <th>{{ t('restocking.table.leadTime') }}</th>
                  <th>{{ t('restocking.table.lineCost') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in recommendation.items" :key="item.item_sku">
                  <td><strong>{{ item.item_sku }}</strong></td>
                  <td>{{ item.item_name }}</td>
                  <td>
                    <span :class="['badge', item.trend]">{{ t('trends.' + item.trend) }}</span>
                  </td>
                  <td>{{ item.shortfall }}</td>
                  <td>{{ formatCurrencyWithDecimals(item.unit_cost, currentCurrency, 2) }}</td>
                  <td>
                    {{ item.recommended_quantity }}
                    <span v-if="item.partial" class="badge warning">{{ t('restocking.partial') }}</span>
                  </td>
                  <td>{{ item.lead_time_days }} {{ t('restocking.days') }}</td>
                  <td><strong>{{ formatCurrencyWithDecimals(item.line_cost, currentCurrency, 2) }}</strong></td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="place-order-row">
            <button
              class="place-order-btn"
              :disabled="recommendation.items.length === 0 || submitting"
              @click="placeOrder"
            >
              {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
            </button>
          </div>
        </template>

        <div v-if="placedOrder" class="success-banner">
          {{ t('restocking.orderPlaced', { orderNumber: placedOrder.order_number, date: formatDate(placedOrder.expected_delivery) }) }}
          <router-link to="/orders">{{ t('restocking.viewInOrders') }}</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale } = useI18n()

    const budget = ref(2000)
    const recommendation = ref({ budget: 0, total_cost: 0, remaining_budget: 0, items: [] })
    const loading = ref(true)
    const error = ref(null)
    const submitting = ref(false)
    const placedOrder = ref(null)

    const loadRecommendations = async () => {
      try {
        loading.value = true
        error.value = null
        recommendation.value = await api.getRestockRecommendations(budget.value)
      } catch (err) {
        error.value = 'Failed to load restock recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    }

    // Debounce budget changes: the slider fires many updates while dragging,
    // so wait for the user to settle before hitting the API.
    let debounceTimer = null
    watch(budget, () => {
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(() => {
        loadRecommendations()
      }, 250)
    })

    const placeOrder = async () => {
      if (submitting.value) return

      // Snapshot the payload at click time so a slider move mid-request can't
      // change what we send after the recommendation list has already been read.
      const payload = {
        budget: budget.value,
        items: recommendation.value.items.map(i => ({
          item_sku: i.item_sku,
          quantity: i.recommended_quantity
        }))
      }

      submitting.value = true
      error.value = null
      try {
        placedOrder.value = await api.createRestockOrder(payload)
      } catch (err) {
        error.value = 'Failed to place restock order: ' + err.message
      } finally {
        submitting.value = false
      }
    }

    const formatDate = (dateString) => {
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return new Date(dateString).toLocaleDateString(locale, {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    }

    onMounted(loadRecommendations)

    return {
      t,
      currentCurrency,
      budget,
      recommendation,
      loading,
      error,
      submitting,
      placedOrder,
      placeOrder,
      formatDate,
      formatCurrencyWithDecimals
    }
  }
}
</script>

<style scoped>
.budget-card {
  margin-bottom: 1.5rem;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
}

.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}

.place-order-row {
  display: flex;
  justify-content: flex-end;
  padding: 1rem;
}

.place-order-btn {
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.625rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}

.place-order-btn:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-btn:disabled {
  background: #94a3b8;
  cursor: not-allowed;
}

.success-banner {
  margin: 1rem;
  padding: 1rem;
  background: #f0fdf4;
  border: 1px solid #16a34a;
  border-radius: 6px;
  color: #16a34a;
  font-size: 0.875rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex-wrap: wrap;
}

.success-banner a {
  color: #16a34a;
  font-weight: 600;
}
</style>
