-- Saffron & Sage restaurant ordering schema (MySQL 8+)
CREATE DATABASE IF NOT EXISTS saffron_sage CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE saffron_sage;

CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(150) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('admin','customer') NOT NULL DEFAULT 'customer',
  phone VARCHAR(30) NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS categories (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(80) NOT NULL,
  slug VARCHAR(90) NOT NULL UNIQUE,
  icon VARCHAR(12) NOT NULL DEFAULT '🍽️',
  description VARCHAR(255) NULL,
  sort_order SMALLINT NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS food_items (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  category_id INT UNSIGNED NOT NULL,
  name VARCHAR(140) NOT NULL,
  description VARCHAR(500) NOT NULL,
  price DECIMAL(10,2) NOT NULL,
  image_url VARCHAR(500) NOT NULL,
  rating DECIMAL(2,1) NOT NULL DEFAULT 4.8,
  review_count INT UNSIGNED NOT NULL DEFAULT 0,
  is_available BOOLEAN NOT NULL DEFAULT TRUE,
  is_featured BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_food_category FOREIGN KEY (category_id) REFERENCES categories(id),
  INDEX idx_food_category (category_id,is_available),
  INDEX idx_food_featured (is_featured,is_available)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS orders (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  status ENUM('Pending','Preparing','Out for Delivery','Delivered','Cancelled') NOT NULL DEFAULT 'Pending',
  total DECIMAL(12,2) NOT NULL DEFAULT 0,
  delivery_name VARCHAR(100) NOT NULL,
  delivery_phone VARCHAR(30) NOT NULL,
  delivery_address VARCHAR(500) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_order_user FOREIGN KEY (user_id) REFERENCES users(id),
  INDEX idx_orders_created (created_at),
  INDEX idx_orders_status (status)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS order_items (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  food_item_id INT UNSIGNED NOT NULL,
  quantity SMALLINT UNSIGNED NOT NULL,
  unit_price DECIMAL(10,2) NOT NULL,
  CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  CONSTRAINT fk_item_food FOREIGN KEY (food_item_id) REFERENCES food_items(id),
  INDEX idx_order_items_food (food_item_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payments (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL UNIQUE,
  amount DECIMAL(12,2) NOT NULL,
  method VARCHAR(40) NOT NULL DEFAULT 'Cash on delivery',
  status ENUM('Pending','Paid','Cancelled','Refunded') NOT NULL DEFAULT 'Pending',
  transaction_reference VARCHAR(120) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_payment_order FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS reviews (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  food_item_id INT UNSIGNED NOT NULL,
  rating TINYINT UNSIGNED NOT NULL,
  comment VARCHAR(500) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT chk_review_rating CHECK (rating BETWEEN 1 AND 5),
  CONSTRAINT fk_review_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_review_food FOREIGN KEY (food_item_id) REFERENCES food_items(id),
  UNIQUE KEY uq_user_food_review (user_id,food_item_id)
) ENGINE=InnoDB;

INSERT IGNORE INTO categories (id,name,slug,icon,description,sort_order) VALUES
(1,'Pizza','pizza','🍕','Oven baked, hand tossed favourites',1),
(2,'Burgers','burgers','🍔','Big, juicy, made to order',2),
(3,'Chinese','chinese','🥡','Wok tossed comfort classics',3),
(4,'Indian','indian','🍛','A little spice, a lot of soul',4),
(5,'Desserts','desserts','🍰','Save room for something sweet',5),
(6,'Beverages','beverages','🥤','Something refreshing to sip',6);

INSERT INTO food_items (category_id,name,description,price,image_url,rating,review_count,is_available,is_featured) VALUES
(1,'The Margherita','San Marzano tomato, fresh mozzarella, basil & a drizzle of olive oil',12.50,'https://images.unsplash.com/photo-1574071318508-1cdbab80d002?auto=format&fit=crop&w=900&q=85',4.9,128,1,1),
(1,'Truffle Garden','Wild mushroom, truffle cream, fontina & fresh thyme',16.00,'https://images.unsplash.com/photo-1593560708920-61dd98c46a4e?auto=format&fit=crop&w=900&q=85',4.8,86,1,1),
(2,'Sage Smash Burger','Double smashed beef, aged cheddar, onion jam & house sauce',14.50,'https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=900&q=85',4.9,213,1,1),
(2,'Crispy Chicken Stack','Buttermilk chicken, pickled slaw, spicy honey & soft brioche',13.00,'https://images.unsplash.com/photo-1606755962773-d324e0a13086?auto=format&fit=crop&w=900&q=85',4.7,74,1,0),
(3,'Chili Sesame Noodles','Silky noodles, sesame chili oil, spring onion & crushed peanuts',13.50,'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=900&q=85',4.8,96,1,1),
(3,'Crispy Chilli Tofu','Golden tofu, peppers & scallions in our sweet chilli glaze',12.00,'https://images.unsplash.com/photo-1547592180-85f173990554?auto=format&fit=crop&w=900&q=85',4.6,58,1,0),
(4,'Butter Chicken Bowl','Slow simmered tomato butter curry, basmati rice & warm naan',15.50,'https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?auto=format&fit=crop&w=900&q=85',4.9,189,1,1),
(4,'Paneer Tikka Plate','Charred paneer, mint chutney, cumin potatoes & fresh greens',14.00,'https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=900&q=85',4.8,91,1,0),
(5,'Pistachio Cloud Cake','Soft vanilla sponge, pistachio cream & seasonal berries',8.00,'https://images.unsplash.com/photo-1578985545062-69928b1d9587?auto=format&fit=crop&w=900&q=85',5.0,66,1,1),
(5,'Warm Chocolate Tart','Dark chocolate ganache, flaky sea salt & vanilla bean cream',8.50,'https://images.unsplash.com/photo-1606313564200-e75d5e30476c?auto=format&fit=crop&w=900&q=85',4.9,81,1,0),
(6,'Rose Lemonade','Fresh squeezed lemon, rose water & a little sparkle',5.00,'https://images.unsplash.com/photo-1513558161293-cdaf765edfd7?auto=format&fit=crop&w=900&q=85',4.8,46,1,0),
(6,'Mango Lassi','Ripe Alphonso mango blended with yogurt & cardamom',6.00,'https://images.unsplash.com/photo-1527661591475-527312dd65f5?auto=format&fit=crop&w=900&q=85',4.9,53,1,0);
