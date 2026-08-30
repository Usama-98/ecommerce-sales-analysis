-- Top 10 customers by total spending
select c.customer_name, sum(o.total_amount) as total_spending
from customers c
join orders o
  on c.customer_id = o.customer_id
group by c.customer_name
order by total_spending desc
limit 10;


-- Monthly revenue
select strftime('%Y-%m', o.order_date) as month, sum(o.total_amount) as revenue
from orders o
group by month
order by month;


-- Revenue by product category
select p.category, sum(oi.quantity * p.price) as revenue
from products p
join order_items oi
  on p.product_id = oi.product_id
group by p.category
order by revenue desc;


-- Customer lifetime value (includes customers with no orders)
select c.customer_name, coalesce(sum(o.total_amount), 0) as lifetime_value
from customers c
left join orders o
  on c.customer_id = o.customer_id
group by c.customer_name
order by lifetime_value desc;


-- Repeat customers (more than one order)
select c.customer_name, count(o.order_id) as total_orders
from customers c
join orders o
  on c.customer_id = o.customer_id
group by c.customer_name
having count(o.order_id) > 1
order by total_orders desc;


-- Top-selling product per category, by revenue
with product_revenue as (
  select p.product_name, p.category,
         sum(p.price * oi.quantity) as revenue
  from products p
  join order_items oi
    on p.product_id = oi.product_id
  group by p.category, p.product_name
),
ranked_products as (
  select category,
         product_name,
         revenue,
         dense_rank() over (partition by category order by revenue desc) as category_rank
  from product_revenue
)
select * from ranked_products where category_rank = 1;


-- Customers who spent above the average customer total
select c.customer_name, sum(o.total_amount) as total_spending
from customers c
join orders o
  on c.customer_id = o.customer_id
group by c.customer_name
having sum(o.total_amount) > (
  select avg(customer_total)
  from (
    select customer_id, sum(total_amount) as customer_total
    from orders
    group by customer_id
  ) t
);


-- Top 3 customers by spending in each city
with customer_spending as (
  select c.customer_name, c.city, sum(o.total_amount) as total_spending
  from customers c
  join orders o
    on c.customer_id = o.customer_id
  group by c.customer_name, c.city
),
customer_rank as (
  select customer_name, city,
         total_spending,
         dense_rank() over (partition by city order by total_spending desc) as city_rank
  from customer_spending
)
select * from customer_rank
where city_rank <= 3;


-- Products that have never been ordered
select p.product_id, p.product_name, oi.quantity
from products p
left join order_items oi
  on p.product_id = oi.product_id
where oi.product_id is null;


-- Highest-revenue product category
with highest_revenue as (
  select p.category, sum(p.price * oi.quantity) as revenue,
         dense_rank() over (order by sum(p.price * oi.quantity) desc) as revenue_rank
  from products p
  join order_items oi
    on p.product_id = oi.product_id
  group by p.category
)
select * from highest_revenue where revenue_rank = 1;


-- Customers who have never placed an order
select c.customer_name, o.order_id
from customers c
left join orders o
  on c.customer_id = o.customer_id
where o.order_id is null;


-- Top 5 customers by total spending
select c.customer_name, sum(o.total_amount) as total_spending
from customers c
join orders o
  on c.customer_id = o.customer_id
group by c.customer_name
order by total_spending desc
limit 5;
