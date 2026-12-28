import base64

from locust import HttpLocust, TaskSet, task
from random import randint, choice


def expected_total(cart, membership):
    """The total the shop's basket shows, in US dollars (no currency cookie is set): item prices from the cart, the
    Premium discount for members (percent of the subtotal, rounded half up to cents), and standard shipping for
    non-members. The shop refuses an order sent without the total the shopper was shown."""
    subtotal = sum(int(round(item["unitPrice"] * 100)) * item["quantity"] for item in cart)
    if membership.get("member"):
        discount = (subtotal * int(membership.get("discountPercent", 10)) + 50) // 100
        return "%.2f" % ((subtotal - discount) / 100.0)
    shipping = int(round(float(membership.get("standardShipping", 4.99)) * 100))
    return "%.2f" % ((subtotal + shipping) / 100.0)


class WebTasks(TaskSet):

    @task
    def load(self):
        base64string = base64.encodestring('%s:%s' % ('user', 'password')).replace('\n', '')

        catalogue = self.client.get("/catalogue").json()
        category_item = choice(catalogue)
        item_id = category_item["id"]

        self.client.get("/")
        self.client.get("/login", headers={"Authorization":"Basic %s" % base64string})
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


class Web(HttpLocust):
    task_set = WebTasks
    min_wait = 0
    max_wait = 0
