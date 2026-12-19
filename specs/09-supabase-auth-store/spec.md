# Spec: Supabase Auth, Storefront, Cart & AI Shopping

- Feature: 09 Supabase Auth, Storefront, Cart & AI Shopping
- Status: Done

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
Add a complete customer-facing experience backed by Supabase Auth and Supabase Postgres: customers sign up or log in when opening the app, get redirected to the QuickBasket Storefront, browse products with real stock limits, manage their cart and place orders (both manually and via the AI Copilot), track orders, and submit refund requests (both manually and via the AI Copilot).

## 2. User stories
- As a customer, I want to sign up or log in when I first open the website so that my cart, orders, and profile are saved to my account.
- As a customer, I want to browse products, see available stock, and add items to my cart manually or by asking the AI Copilot, without exceeding available stock.
- As a customer, I want to check out my cart with delivery details (Cash on Delivery or Card on Delivery) so that my order is placed and product stock is updated.
- As a customer, I want to track my orders and request refunds either manually from the UI or through the AI Copilot.

## 3. Rules
- Customers must authenticate before accessing the Storefront, Cart, Checkout, and My Orders.
- Product stock is the purchase limit: a customer cannot add to cart or check out more units of an item than are currently in stock.
- Delivery fee is Rs 100 flat on every non-empty order.
- Payment methods are Cash on Delivery (`cod`) and Card on Delivery (`card`).
- Manual and AI refund requests must still follow QuickBasket's Python refund eligibility rules and staff-approval workflow.
- Existing guardrails, logging, and offline tests must remain intact.

## 4. Acceptance criteria
- **AUTH-1:** Unauthenticated visitors see the Login / Sign Up screen; successful login or sign up redirects to the Storefront.
- **AUTH-2:** Protected endpoints (`/cart`, `/checkout`, `/my-orders`, `/refund-request`) return 401 without a valid bearer token.
- **CART-1:** Adding or updating a cart item succeeds when `1 <= qty <= product.stock` and fails with 400 when `qty > product.stock` or `product.stock == 0`.
- **CHECKOUT-1:** Checkout creates an order in `orders` and `order_items`, decrements `products.stock`, clears `cart_items`, and applies Rs 100 flat delivery fee.
- **AI-SHOP-1:** Authenticated chat requests support streaming (`/chat/stream`), quantity-picker pop-up (`propose_cart_items`), batch add (`add_multiple_to_cart`), and instant off-topic/injection guardrails.
- **TRACK-REFUND-1:** Users can track their own orders and submit refund requests by product name (validating QuickBasket rules on both legacy and Supabase orders).

## 5. Edge cases
- Out-of-stock products (`stock == 0`) cannot be added to cart.
- Checkout with an empty cart returns 400.
- If stock changed before checkout so `cart_qty > stock`, checkout is rejected cleanly without partial writes.
- Offline unit/API tests run with a fake Supabase DB and fake model with zero network calls.

## 6. Not included
- Staff Portal changes or `staff_keys` staff registration flow (deferred to a later feature).

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| What is the purchase limit? | Available `stock` in Supabase `products` table (no fixed PKR cap). |
| Should Supabase tables be created? | Already created in Supabase (`products`, `cart_items`, `orders`, `order_items`, `profiles`, `staff_keys`). |
| Should Staff Portal be updated now? | No, focus on the customer/user experience first. |

## 8. Change log
- v1 (2026-12-19): first version
