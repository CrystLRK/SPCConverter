"""Wheel routing scoped to a canvas subtree, with bounded local bindings."""
class LocalWheel:
    def __init__(self, canvas, body):
        self.canvas = canvas; self.body = body; self.remainder = 0
        self.top = canvas.winfo_toplevel()
        self.binding = self.top.bind('<MouseWheel>', self.on_wheel, add='+')
        self.destroy_binding = canvas.bind('<Destroy>', self.destroy, add='+')

    def on_wheel(self, event):
        try:
            widget = self.top.winfo_containing(event.x_root, event.y_root)
            current = widget
            while current is not None and current not in (self.body, self.canvas):
                if current.winfo_class() in ('Treeview','Listbox','TCombobox','Text'):
                    return None
                current = getattr(current, 'master', None)
            if current is None or not self.canvas.winfo_ismapped(): return None
            first, last = self.canvas.yview()
            if last - first >= .999: return None
            delta = getattr(event, 'delta', 0)
            if not delta: return None
            if delta > 0 and first <= 0 or delta < 0 and last >= 1:
                self.remainder = 0; return None
            self.remainder += delta
            steps = int(self.remainder / 120)
            if steps:
                self.remainder -= steps * 120
                self.canvas.yview_scroll(-steps, 'units')
            return 'break'
        except Exception:
            return None

    def destroy(self, event=None):
        if event is not None and event.widget is not self.canvas: return
        if self.binding:
            self.top.unbind('<MouseWheel>', self.binding); self.binding = None
