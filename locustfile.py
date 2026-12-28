import base64

from locust import HttpLocust, TaskSet, task
from random import randint, choice


def expected_total(cart, membership):
    """The total the shop's basket (or buy-now page) shows, in US dollars (no currency cookie is set): item prices from the cart, the
    Premium discount for members (percent of the subtotal, rounded half up to cents), and standard shipping for
    non-members. The shop refuses an order sent without the total the shopper was shown."""
    subtotal = sum(int(round(item["unitPrice"] * 100)) * item["quantity"] for item in cart)
    if membership.get("member"):
        discount = (subtotal * int(membership.get("discountPercent", 10)) + 50) // 100
        return "%.2f" % ((subtotal - discount) / 100.0)
    shipping = int(round(float(membership.get("standardShipping", 4.99)) * 100))
    return "%.2f" % ((subtotal + shipping) / 100.0)


class WebTasks(TaskSet):

    def login(self):
        base64string = base64.encodestring('%s:%s' % ('user', 'password')).replace('\n', '')
        self.client.get("/login", headers={"Authorization":"Basic %s" % base64string})

    @task(3)
    def load(self):
        catalogue = self.client.get("/catalogue").json()
        category_item = choice(catalogue)
        item_id = category_item["id"]

        self.client.get("/")
        self.login()
        self.client.get("/category.html")
        self.client.get("/detail.html?id={}".format(item_id))
        self.client.delete("/cart")
        self.client.post("/cart", json={"id": item_id, "quantity": 1})
        self.client.get("/basket.html")
        cart = self.client.get("/cart").json()
        membership = self.client.get("/membership").json()
        # Placing an order must come from the shop's own scripts (X-Requested-With), with the total shown.
        self.client.post("/orders", json={"expectedTotal": expected_total(cart, membership)},
                         headers={"X-Requested-With": "XMLHttpRequest"})


    @task(1)
    def buy_now(self):
        """Buy now: one sock straight from its product page, priced from the catalogue, without the cart."""
        catalogue = self.client.get("/catalogue").json()
        item = choice(catalogue)
        item_id = item["id"]

        self.client.get("/")
        self.login()
        self.client.get("/detail.html?id={}".format(item_id))
        self.client.get("/basket.html?buyNow={}&quantity=1".format(item_id), name="/basket.html?buyNow=[id]")
        sock = self.client.get("/catalogue/{}".format(item_id), name="/catalogue/[id]").json()
        membership = self.client.get("/membership").json()
        line = [{"unitPrice": sock["price"], "quantity": 1}]
        self.client.post("/orders", json={"buyNow": {"itemId": item_id, "quantity": 1},
                                          "expectedTotal": expected_total(line, membership)},
                         headers={"X-Requested-With": "XMLHttpRequest"}, name="/orders (buy now)")


    @task(1)
    def track_order(self):
        """Order tracking and returns: the customer's newest order page, with its returns and replacements."""
        self.client.get("/")
        self.login()
        self.client.get("/customer-orders.html")
        orders = self.client.get("/orders").json()
        if not orders:
            return
        newest = sorted(orders, key=lambda o: o.get("date", ""))[-1]
        order_id = newest["_links"]["self"]["href"].split("/")[-1]
        self.client.get("/customer-order.html?order=/orders/{}".format(order_id), name="/customer-order.html?order=[id]")
        self.client.get("/orders/{}".format(order_id), name="/orders/[id]")
        self.client.get("/orders/{}/returns".format(order_id), name="/orders/[id]/returns")


class Web(HttpLocust):
    task_set = WebTasks
    min_wait = 0
    max_wait = 0
