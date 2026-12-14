"""QuickBite DFD (Level 0, Level 1, Level 2 of 0.4) + Data Dictionary, in the format of the sample PDF."""
import sys
from reportlab.lib.colors import Color, black, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle
from reportlab.pdfgen import canvas

W, H = A4
PANEL = Color(0.975, 0.975, 0.975)
ROW = Color(0.85, 0.85, 0.85)
LF = 5.6          # flow label font size
c = None


def Y(y):         # top-down coordinates -> ReportLab
    return H - y


# ------------------------------------------------------------------ shapes
def entity(x, y, w, h, name):
    c.setLineWidth(0.8)
    c.setStrokeColor(black)
    c.setFillColor(white)
    c.rect(x, Y(y + h), w, h, fill=1)
    c.setFillColor(black)
    c.setFont("Helvetica", 6.8)
    c.drawCentredString(x + w / 2, Y(y + 10), name)


def process(x, y, w, h, num, name, dashed=False):
    c.setLineWidth(0.8)
    c.setFillColor(white)
    if dashed:
        c.setDash(2, 2)
    c.roundRect(x, Y(y + h), w, h, 4, fill=1)
    if not dashed:
        c.line(x, Y(y + 11), x + w, Y(y + 11))
    c.setDash()
    c.setFillColor(black)
    c.setFont("Helvetica", 6.2)
    c.drawCentredString(x + w / 2, Y(y + 8), num)
    c.setFont("Helvetica", 6.6)
    lines = name.split("\n")
    for i, ln in enumerate(lines):
        c.drawCentredString(x + w / 2, Y(y + 21 + i * 8), ln)


def store(x, y, w, h, sid, name, dup=False):
    c.setLineWidth(0.8)
    c.setFillColor(white)
    c.rect(x, Y(y + h), w, h, fill=1)
    c.line(x + 16, Y(y), x + 16, Y(y + h))
    if dup:  # duplicated store marker
        c.line(x + 3, Y(y), x + 3, Y(y + h))
    c.setFillColor(black)
    c.setFont("Helvetica", 6.0)
    c.drawCentredString(x + 8 + (1.5 if dup else 0), Y(y + h / 2 + 2), sid)
    c.setFont("Helvetica", 6.6)
    c.drawCentredString(x + 16 + (w - 16) / 2, Y(y + h / 2 + 2.3), name)


def arrow(pts, label=None, seg=0, where="above", t=0.5, dx=0, dy=0, both=False):
    """Orthogonal polyline from pts[0] to pts[-1] with an arrowhead at the end.
    The label is placed on segment `seg` at fraction t."""
    c.setLineWidth(0.7)
    c.setStrokeColor(black)
    p = c.beginPath()
    p.moveTo(pts[0][0], Y(pts[0][1]))
    for px, py in pts[1:]:
        p.lineTo(px, Y(py))
    c.drawPath(p, stroke=1, fill=0)
    _head(pts[-2], pts[-1])
    if both:
        _head(pts[1], pts[0])
    if label:
        (x1, y1), (x2, y2) = pts[seg], pts[seg + 1]
        mx, my = x1 + (x2 - x1) * t + dx, y1 + (y2 - y1) * t + dy
        c.setFont("Helvetica", LF)
        lines = label.split("\n")
        if y1 == y2:   # horizontal segment: text above it
            base = my - 2.2 - (len(lines) - 1) * 6.4 if where == "above" else my + 6.4
            for i, ln in enumerate(lines):
                c.drawCentredString(mx, Y(base + i * 6.4), ln)
        else:          # vertical segment: text beside it
            for i, ln in enumerate(lines):
                yy = my - (len(lines) - 1) * 3.2 + i * 6.4 + 2
                if where == "left":
                    c.drawRightString(mx - 3, Y(yy), ln)
                elif where == "right":
                    c.drawString(mx + 3, Y(yy), ln)
                else:  # centered on the line with a white box
                    tw = c.stringWidth(ln, "Helvetica", LF)
                    c.setFillColor(PANEL)
                    c.rect(mx - tw / 2 - 1, Y(yy + 1.6), tw + 2, 6.6, stroke=0, fill=1)
                    c.setFillColor(black)
                    c.drawCentredString(mx, Y(yy), ln)


def _head(a, b):
    (x1, y1), (x2, y2) = a, b
    s = 4.2
    c.setFillColor(black)
    p = c.beginPath()
    if y1 == y2:
        d = 1 if x2 > x1 else -1
        p.moveTo(x2, Y(y2)); p.lineTo(x2 - d * s, Y(y2) + s * 0.5); p.lineTo(x2 - d * s, Y(y2) - s * 0.5)
    else:
        d = 1 if y2 > y1 else -1     # +1 = pointing down the page
        p.moveTo(x2, Y(y2)); p.lineTo(x2 - s * 0.5, Y(y2) + d * s); p.lineTo(x2 + s * 0.5, Y(y2) + d * s)
    p.close()
    c.drawPath(p, stroke=0, fill=1)


def panel(x, y, w, h):
    c.setFillColor(PANEL)
    c.setStrokeColor(PANEL)
    c.rect(x, Y(y + h), w, h, fill=1, stroke=0)
    c.setStrokeColor(black)


def caption(text, y):
    c.setFont("Times-Roman", 15)
    c.setFillColor(black)
    c.drawCentredString(W / 2, Y(y), text)
    tw = c.stringWidth(text, "Times-Roman", 15)
    c.setLineWidth(0.8)
    c.line(W / 2 - tw / 2, Y(y + 2.5), W / 2 + tw / 2, Y(y + 2.5))


# ------------------------------------------------------------------ LEVEL 0
def level0():
    panel(28, 190, 540, 430)
    sx, sy, sw, sh = 200, 280, 210, 230
    process(sx, sy, sw, sh, "0", "QuickBite Online Food Delivery System")
    entity(35, 290, 72, 200, "Customer")
    entity(475, 330, 82, 110, "Restaurant")
    entity(195, 205, 110, 32, "Admin")
    entity(320, 205, 110, 32, "Payment Gateway")
    c.setFont("Helvetica", 5.6); c.drawCentredString(375, Y(225), "(simulated: UPI / Card / COD)")
    entity(215, 575, 175, 32, "Delivery Partner")

    ins = ["Registration / Login Credentials", "Profile & Address", "Search Query", "Cart Items",
           "Checkout & Payment Details", "Complaint"]
    for i, t in enumerate(ins):
        y = 302 + i * 13
        arrow([(107, y), (sx, y)], t)
    outs = ["Session / Dashboard Access", "Restaurant & Menu List", "Cart Summary (Fee, ETA, Total)",
            "Order Confirmation", "Order Status Notification", "Complaint Response"]
    for i, t in enumerate(outs):
        y = 392 + i * 13
        arrow([(sx, y), (107, y)], t)

    # admin (above the system)
    arrow([(212, 237), (212, sy)], "Login\nCredentials", where="center", t=0.35)
    arrow([(240, 237), (240, sy)], "Account\nActivation", where="center", t=0.68)
    arrow([(268, 237), (268, sy)], "Complaint\nResolution", where="center", t=0.35)
    arrow([(294, sy), (294, 237)], "Stats &\nComplaints", where="center", t=0.32)
    # payment gateway
    arrow([(345, sy), (345, 237)], "Payment\nRequest", where="center", t=0.5)
    arrow([(400, 237), (400, sy)], "Payment\nStatus", where="center", t=0.5)

    # restaurant
    rins = ["Registration / Login Credentials", "Menu Updates & Open/Closed", "Accept / Reject & Prep Status"]
    for i, t in enumerate(rins):
        y = 345 + i * 16
        arrow([(475, y), (sx + sw, y)], t)
    arrow([(sx + sw, 410), (475, 410)], "New Order Alert")
    arrow([(sx + sw, 426), (475, 426)], "Order Delivered Notice")

    # delivery partner (below the system)
    arrow([(235, 575), (235, sy + sh)], "Login\nCredentials", where="center", t=0.35)
    arrow([(282, 575), (282, sy + sh)], "Task\nAcceptance", where="center", t=0.68)
    arrow([(328, 575), (328, sy + sh)], "Pickup /\nDelivery Status", where="center", t=0.35)
    arrow([(372, sy + sh), (372, 575)], "Tasks, Nav.\nLink, Earnings", where="center", t=0.68)
    caption("LEVEL 0 DFD", 680)


def _vl(x, y, lines, side):
    c.setFont("Helvetica", LF)
    for i, ln in enumerate(lines):
        if side == "left":
            c.drawRightString(x, Y(y + i * 6.4), ln)
        else:
            c.drawString(x, Y(y + i * 6.4), ln)


# ------------------------------------------------------------------ LEVEL 1
def level1():
    panel(18, 56, 560, 710)
    px, pw, ph = 175, 115, 44
    P = {1: 110, 2: 195, 3: 275, 4: 360, 5: 455, 6: 540, 7: 625}
    names = {1: "Manage Accounts & Profiles", 2: "Browse & Manage Menus", 3: "Manage Cart",
             4: "Process Order & Payment", 5: "Manage Delivery", 6: "Track Order & Notify",
             7: "Administer & Handle Complaints"}
    for k, y in P.items():
        process(px, y, pw, ph, f"0.{k}", names[k])
    R = px + pw   # 290
    sx, sw, sh = 342, 90, 17

    entity(25, 110, 68, 600, "Customer")
    entity(458, 110, 72, 222, "Restaurant")
    entity(458, 416, 72, 34, "Payment Gateway")
    c.setFont("Helvetica", 5.2); c.drawCentredString(494, Y(444), "(simulated)")
    entity(458, 463, 72, 60, "Delivery Partner")
    entity(175, 705, 115, 38, "Admin")

    # ---- 0.1
    y = P[1]
    arrow([(93, y + 14), (px, y + 14)], "Login / Registration")
    arrow([(93, y + 26), (px, y + 26)], "Profile & Address")
    arrow([(px, y + 38), (93, y + 38)], "Session / Dashboard Access")
    store(sx, y + 22, sw, sh, "D1", "Users & Accounts")
    arrow([(R, y + 26), (sx, y + 26)], "Account Data", where="above")
    arrow([(sx, y + 35), (R, y + 35)], "Stored Credentials", where="below")
    arrow([(458, y + 8), (R, y + 8)], "Login / Registration")
    # long credential lanes (delivery partner, admin x2)
    arrow([(525, 515), (540, 515), (540, 72), (265, 72), (265, y)], "Login / Registration", seg=2, t=0.3)
    arrow([(290, 715), (552, 715), (552, 82), (240, 82), (240, y)], "Login Credentials", seg=2, t=0.3)
    arrow([(290, 727), (564, 727), (564, 92), (215, 92), (215, y)], "User & Restaurant Activation", seg=2, t=0.35)

    # ---- 0.2
    y = P[2]
    arrow([(93, y + 18), (px, y + 18)], "Search Query")
    arrow([(px, y + 32), (93, y + 32)], "Restaurant & Menu List")
    arrow([(458, y + 8), (R, y + 8)], "Menu Updates & Open/Closed")
    store(sx, y + 20, sw, sh, "D2", "Restaurants & Menu")
    arrow([(R, y + 24), (sx, y + 24)], "Menu Data")
    arrow([(sx, y + 33), (R, y + 33)], "Menu Details", where="below")
    arrow([(387, y + 37), (387, 262), (232, 262), (232, P[3])], "Item Price & Availability", seg=1, t=0.45)

    # ---- 0.3
    y = P[3]
    arrow([(93, y + 18), (px, y + 18)], "Cart Items")
    arrow([(px, y + 32), (93, y + 32)], "Cart Summary (Fee/ETA/Total)")
    store(sx, y + 20, sw, sh, "D3", "Cart")
    arrow([(R, y + 24), (sx, y + 24)], "Cart Data")
    arrow([(sx, y + 33), (R, y + 33)], "Cart Details", where="below")
    arrow([(387, y + 37), (387, 336), (200, 336), (200, P[4])], "Cart Details", seg=1, t=0.3)

    # ---- 0.4
    y = P[4]
    arrow([(93, y + 18), (px, y + 18)], "Checkout & Payment Details")
    arrow([(px, y + 32), (93, y + 32)], "Order Confirmation / Declined")
    arrow([(485, 332), (485, 352), (255, 352), (255, y)], "Accept / Reject & Prep Status", seg=1, t=0.55)
    arrow([(270, y), (270, 344), (470, 344), (470, 332)], "New Order Alert", seg=1, t=0.62)
    store(sx, y + 8, sw, sh, "D4", "Orders")
    store(sx, y + 29, sw, sh, "D5", "Payments")
    arrow([(R, y + 13), (sx, y + 13)], "Order Record")
    arrow([(R, y + 36), (sx, y + 36)], "Payment Record")
    store(sx, 410, sw, sh, "D1", "Users & Accounts", dup=True)
    arrow([(sx, 418), (300, 418), (300, y + ph)], "Address", seg=0, t=0.5, where="above")
    arrow([(R - 25, y + ph), (R - 25, 434), (458, 434)], "Payment Request", seg=1, t=0.7)
    arrow([(458, 443), (R - 10, 443), (R - 10, y + ph)], "Payment Status", seg=0, t=0.3, where="below")
    arrow([(205, y + ph), (205, P[5])], "Accepted\nOrder", where="left")

    # ---- 0.5
    y = P[5]
    arrow([(458, 470), (R, 470)], "Task Acceptance & Status")
    arrow([(R, 482), (458, 482)], "Available Tasks & Nav. Link")
    store(sx, 491, sw, sh, "D4", "Orders", dup=True)
    arrow([(R, 495), (sx, 495)], "Assignment", where="above", t=0.45)
    store(sx, 518, sw, sh, "D6", "Order Events")
    arrow([(255, y + ph), (255, 526), (sx, 526)], "Status Event", seg=1, t=0.6)

    # ---- 0.6
    y = P[6]
    arrow([(387, 535), (387, 552), (R, 552)], "Delivery Status & Timeline", seg=1, t=0.5, where="above")
    arrow([(px, y + 26), (93, y + 26)], "Order Status Notification")
    store(sx, y + 24, sw, sh, "D7", "Notifications")
    arrow([(R, y + 32), (sx, y + 32)], "Notification")
    arrow([(sx + sw, y + 32), (500, y + 32), (500, 523)], "Notifications", seg=0, t=0.5)

    # ---- 0.7
    y = P[7]
    arrow([(93, y + 16), (px, y + 16)], "Complaint")
    arrow([(px, y + 30), (93, y + 30)], "Complaint Response")
    arrow([(sx + sw, 373), (444, 373), (444, 612), (R, 612), (R, y + 6)], None)
    arrow([(sx + sw, 397), (438, 397), (438, 606), (300, 606), (300, y)], None)
    c.setFont("Helvetica", LF)
    c.drawCentredString(370, Y(604), "Payment Records")
    c.drawCentredString(387, Y(618), "Order History")
    store(sx, y + 26, sw, sh, "D8", "Complaints")
    arrow([(R, y + 34), (sx, y + 34)], "Complaint Record")
    arrow([(205, 705), (205, y + ph)], "Complaint\nResolution", where="left")
    arrow([(255, y + ph), (255, 705)], "Stats &\nComplaints", where="right")
    caption("LEVEL 1 DFD", 795)


# ------------------------------------------------------------------ LEVEL 2 (0.4)
def level2():
    panel(28, 150, 540, 545)
    px, pw, ph = 190, 125, 44
    Ps = {1: 170, 2: 262, 3: 354, 4: 446, 5: 538}
    names = {1: "Validate Cart & Address", 2: "Process Payment\n(Simulated Gateway)", 3: "Create Order",
             4: "Notify Customer & Restaurant", 5: "Handle Restaurant Decision"}
    for k, y in Ps.items():
        process(px, y, pw, ph, f"4.{k}", names[k])
    R = px + pw                     # 315
    mid = px + pw / 2               # 252.5
    entity(40, 170, 75, 420, "Customer")
    entity(495, 262, 65, 44, "Payment Gateway")
    entity(495, 440, 65, 130, "Restaurant")
    sx, sw, sh = 378, 100, 17

    # 4.1
    arrow([(115, 186), (px, 186)], "Checkout & Payment Details")
    arrow([(px, 202), (115, 202)], "Validation Error")
    store(sx, 165, sw, sh, "D3", "Cart")
    store(sx, 188, sw, sh, "D2", "Restaurants & Menu")
    store(sx, 211, sw, sh, "D1", "Users & Accounts")
    arrow([(sx, 173), (R, 173)], "Cart Items")
    arrow([(sx, 196), (R, 196)], "Price & Availability")
    arrow([(sx, 219), (350, 219), (350, 208), (R, 208)], "Address", seg=0, t=0.45, where="below")
    arrow([(mid, 214), (mid, 262)], "Validated Bill &\nPayment Method", where="right")
    # 4.2
    arrow([(R, 276), (495, 276)], "Payment Request")
    arrow([(495, 294), (R, 294)], "Payment Status (Approved / Declined)")
    arrow([(px, 290), (115, 290)], "Payment Declined\n(cart unchanged)")
    arrow([(mid, 306), (mid, 354)], "Approved Payment / COD", where="right")
    # 4.3
    store(sx, 349, sw, sh, "D4", "Orders")
    store(sx, 372, sw, sh, "D5", "Payments")
    store(sx, 395, sw, sh, "D3", "Cart", dup=True)
    arrow([(R, 357), (sx, 357)], "Order, Items & Event")
    arrow([(R, 380), (sx, 380)], "Payment Record")
    arrow([(R - 15, 398), (R - 15, 403), (sx, 403)], "Clear Cart", seg=1, t=0.55)
    arrow([(mid, 398), (mid, 446)], "Order Details", where="right")
    # 4.4
    store(sx, 445, sw, sh, "D7", "Notifications")
    arrow([(R, 453), (sx, 453)], "Notification")
    arrow([(px, 468), (115, 468)], "Order Confirmation")
    arrow([(R, 478), (495, 478)], "New Order Alert")
    arrow([(mid, 490), (mid, 538)], "Order Placed", where="right")
    # 4.5
    arrow([(495, 552), (R, 552)], "Accept / Reject & Prep Status")
    arrow([(px, 562), (115, 562)], "Status Update")
    store(sx, 590, sw, sh, "D5", "Payments", dup=True)
    store(sx, 613, sw, sh, "D4", "Orders", dup=True)
    arrow([(R, 572), (350, 572), (350, 598), (sx, 598)], "Refund / Cancel", seg=0, t=1.0, dx=10)
    arrow([(300, 582), (300, 621), (sx, 621)], "Order Status", seg=1, t=0.55)
    arrow([(230, 582), (230, 640)], "Accepted\nOrder", where="left")
    process(185, 640, 100, 36, "0.5", "Manage Delivery", dashed=True)
    caption("LEVEL 2 DFD (Expansion of Process 0.4)", 735)


# ------------------------------------------------------------------ DATA DICTIONARY
DD = [
    ("Users & Accounts (D1)", "Data Store", "Accounts of customers, restaurant owners, delivery partners and admins, with sessions and saved addresses",
     "{users: id, name, email, phone, password_hash, role, is_active} + {sessions: token_hash, user_id, expires_at} + {addresses: id, user_id, label, line, city, pincode, is_default}",
     "Process: Manage Accounts & Profiles", "Processes: Manage Accounts & Profiles, Process Order & Payment", "Text / Number"),
    ("Restaurants & Menu (D2)", "Data Store", "Restaurants and their menu items", "{restaurants: id, owner_id, name, cuisine, area, address, is_open, is_active} + {menu_items: id, restaurant_id, name, category, price, is_veg, is_available}",
     "Process: Browse & Manage Menus", "Processes: Browse & Manage Menus, Manage Cart, Process Order & Payment", "Text / Number"),
    ("Cart (D3)", "Data Store", "Items a customer has added before checkout (one restaurant per cart)", "{cart_items: id, user_id, menu_item_id, qty}",
     "Process: Manage Cart", "Process: Process Order & Payment", "Number"),
    ("Orders (D4)", "Data Store", "Placed orders, their items, status and delivery partner", "{orders: id, customer_id, restaurant_id, delivery_partner_id, delivery_address, subtotal, delivery_fee, total, eta_minutes, status, payment_method, payment_status, created_at} + {order_items: order_id, name, price, qty}",
     "Processes: Process Order & Payment, Manage Delivery", "Processes: Manage Delivery, Track Order & Notify, Administer & Handle Complaints", "Text / Number / Date"),
    ("Payments (D5)", "Data Store", "One payment record per order", "{payments: id, order_id, method, amount, status, txn_ref, detail}",
     "Process: Process Order & Payment", "Process: Administer & Handle Complaints", "Text / Number"),
    ("Order Events (D6)", "Data Store", "Timeline of every status change of an order", "{order_events: id, order_id, status, created_at}",
     "Processes: Process Order & Payment, Manage Delivery", "Process: Track Order & Notify", "Text / Date"),
    ("Notifications (D7)", "Data Store", "In-app messages for every user role", "{notifications: id, user_id, order_id, message, is_read, created_at}",
     "Process: Track Order & Notify", "External Entities: Customer, Restaurant, Delivery Partner, Admin", "Text / Date"),
    ("Complaints (D8)", "Data Store", "Customer complaints and their resolution", "{complaints: id, user_id, order_id, subject, description, status, admin_response, resolved_at}",
     "Process: Administer & Handle Complaints", "External Entities: Admin, Customer", "Text"),
    ("Cart Items", "Data Flow", "Items added, changed or removed by the customer", "{Menu_Item_ID, Qty}", "External Entity: Customer", "Process: Manage Cart", "Number"),
    ("Cart Summary", "Data Flow", "Cart shown before checkout (FR4)", "{Items[], Subtotal, Delivery_Fee (Rs 30), ETA (25 + 1 min per extra item), Total}", "Process: Manage Cart", "External Entity: Customer", "Number / Time"),
    ("Checkout & Payment Details", "Data Flow", "Order request with delivery address and payment method", "{Address_ID, Payment_Method (UPI / CARD / COD), UPI_ID | Card_No, Expiry, CVV, Name}", "External Entity: Customer", "Process: Process Order & Payment", "Text"),
    ("Payment Request", "Data Flow", "Amount and details sent to the simulated gateway", "{Amount, Method, UPI_ID | Card details}", "Process: Process Order & Payment", "External Entity: Payment Gateway", "Number / Text"),
    ("Payment Status", "Data Flow", "Gateway reply: approved or declined", "{Status (SUCCESS / PENDING / declined), Txn_Ref, Detail (e.g. 'Card ending 1111')}", "External Entity: Payment Gateway", "Process: Process Order & Payment", "Text"),
    ("New Order Alert", "Data Flow", "Placed order sent to the restaurant", "{Order_ID, Total, Payment_Method}", "Process: Process Order & Payment", "External Entity: Restaurant", "Text / Number"),
    ("Accept / Reject & Prep Status", "Data Flow", "Restaurant decision and preparation steps", "{Order_ID, Status (ACCEPTED / REJECTED / PREPARING / READY)}", "External Entity: Restaurant", "Process: Process Order & Payment", "Text"),
    ("Available Tasks & Navigation Link", "Data Flow", "Unassigned accepted orders shown to delivery partners", "{Order_ID, Pickup_Address, Drop_Address, Customer_Phone, Navigation_URL}", "Process: Manage Delivery", "External Entity: Delivery Partner", "Text"),
    ("Task Acceptance & Status", "Data Flow", "Partner claims a task and reports pickup / delivery", "{Order_ID, Action (accept / pickup / deliver)}", "External Entity: Delivery Partner", "Process: Manage Delivery", "Text"),
    ("Order Status Notification", "Data Flow", "Live status sent to the customer", "{Order_ID, Status, Events[], ETA}", "Process: Track Order & Notify", "External Entity: Customer", "Text / Time"),
    ("Complaint", "Data Flow", "Complaint raised by a customer", "{Order_ID (optional), Subject, Description}", "External Entity: Customer", "Process: Administer & Handle Complaints", "Text"),
    ("Stats & Complaints", "Data Flow", "Dashboard summary for the admin", "{Users, Restaurants, Orders, Revenue, Open_Complaints, Complaints[]}", "Process: Administer & Handle Complaints", "External Entity: Admin", "Document"),
]


def data_dictionary():
    head = ParagraphStyle("h", fontName="Times-BoldItalic", fontSize=10.5, alignment=1)
    name = ParagraphStyle("n", fontName="Times-Italic", fontSize=9.5, alignment=2, leading=11.5)
    cell = ParagraphStyle("c", fontName="Times-Roman", fontSize=7.6, leading=9.2)
    cols = ["Name", "Type", "Description", "Composition", "Source", "Destination", "Format"]
    widths = [78, 44, 78, 120, 72, 80, 50]
    rows = [[Paragraph(h, head) for h in cols]]
    for r in DD:
        rows.append([Paragraph(r[0], name)] + [Paragraph(v, cell) for v in r[1:]])
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, black),
             ("LINEAFTER", (0, 1), (0, -1), 0.8, black), ("TOPPADDING", (0, 0), (-1, -1), 4),
             ("BOTTOMPADDING", (0, 1), (-1, -1), 6)]
    for i in range(1, len(rows)):
        style.append(("BACKGROUND", (1, i), (-1, i), ROW))
    first = True
    data = rows[1:]
    while data:
        top = 95 if first else 50
        if first:
            c.setFont("Times-Roman", 15)
            c.drawCentredString(W / 2, Y(70), "DATA DICTIONARY")
            tw = c.stringWidth("DATA DICTIONARY", "Times-Roman", 15)
            c.line(W / 2 - tw / 2, Y(72.5), W / 2 + tw / 2, Y(72.5))
        # fit as many rows as possible
        n = len(data)
        while n > 0:
            t = Table([rows[0]] + data[:n], colWidths=widths)
            t.setStyle(TableStyle([x for x in style if x[0] != "BACKGROUND"] +
                                  [("BACKGROUND", (1, i), (-1, i), ROW) for i in range(1, n + 1)]))
            _, th = t.wrap(0, 0)
            if th <= H - top - 40:
                break
            n -= 1
        t.drawOn(c, (W - sum(widths)) / 2, Y(top) - th)
        data = data[n:]
        c.showPage()
        first = False


def main(out):
    global c
    c = canvas.Canvas(out, pagesize=A4)
    c.setTitle("QuickBite - DFD and Data Dictionary")
    c.setAuthor("Abhinandan Das")
    level0(); c.showPage()
    level1(); c.showPage()
    level2(); c.showPage()
    data_dictionary()
    c.save()


if __name__ == "__main__":
    main(sys.argv[1])
