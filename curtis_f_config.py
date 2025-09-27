from tkinter import Tk, ttk, StringVar, Label, Entry, Button
from canopen.objectdictionary import ODVariable, ODRecord
from canopen.sdo.base import SdoVariable
from canopen import Network


class Controller:
  def __init__(self) -> None:
    self.network = Network()
    self.namemap = dict()
    self.node = self.network.add_node(0x26, 'curtis_f_series.eds')
    self.candict = self.node.object_dictionary
    self.connected = self.connect()

  def connect(self) -> bool:
    try: self.network.connect(interface='pcan', channel='PCAN_USBBUS1', bitrate=250000)
    except: return False
    return True
  
  def get_var(self, name:str) -> ODVariable | None:
    if not self.node: return None
    if name not in self.namemap: return None
    var = self.candict[self.namemap[name]]
    assert isinstance(var, ODVariable)
    return var
  
  def get_sdo_var(self, name:str) -> SdoVariable | None:
    if not self.node: return None
    if name not in self.namemap: return None
    if not self.connected: self.connected = self.connect()
    var = self.node.sdo[self.namemap[name]]
    assert isinstance(var, SdoVariable)
    return var


class GUI(Tk):
  def __init__(self) -> None:
    super().__init__()
    self.title(f"Curtis F Series Configuration")
    self.geometry("1000x600")
    self.treeview = ttk.Treeview(self)
    self.treescroll = ttk.Scrollbar(self, orient="vertical", command=self.treeview.yview)
    self.info_var = StringVar()
    self.info_area = Label(self, textvariable=self.info_var, width=75, height=10, justify='center', anchor='center')
    self.entry_var = StringVar()
    self.entry = Entry(self, width=20, textvariable=self.entry_var)
    self.out_var = StringVar()
    self.output_area = Label(self, textvariable=self.out_var, width=50, height=1, justify='center', anchor='center')
    self.set_button = Button(self, text='Set', command=self.set_value)
    self.selection = ""
    self.controller = Controller()

  def run(self) -> None:
    validcall = self.register(self.validinput)
    self.entry.config(validate="key", validatecommand=(validcall, '%P'))
    self.tree_populate()
    self.entry_var.trace_add('write', self.entrychanged)
    self.treeview.bind("<ButtonRelease-1>", self.tree_select)
    self.treeview.grid(row=0, column=0, sticky='nwse', rowspan=4)
    self.treescroll.grid(row=0, column=1, rowspan=4, sticky='ns')
    self.treeview.configure(yscrollcommand=self.treescroll.set)
    self.rowconfigure(0, weight=1)
    self.columnconfigure(0, minsize=300, weight=1)
    self.columnconfigure(2, weight=2)
    self.info_area.grid(row=0,column=2, sticky='nwe')
    self.entry.grid(row=1, column=2, pady=10, padx=10)
    self.output_area.grid(row=2, column=2, sticky='ew',pady=10, padx=10)
    self.set_button.grid(row=3, column=2, sticky='ew',pady=10, padx=10)
    self.mainloop()

  def tree_insert(self, v, done) -> None:
    cats = ['']+v.description.split('/')[:-1]
    for ai,bi in zip(range(len(cats)),range(1,len(cats))):
      pa,pb = '/'.join(cats[:ai+1]), '/'.join(cats[:bi+1])
      p = (pa,pb)
      if p not in done:
        done.append(p)
        self.treeview.insert(pa,'end',pb,text=cats[bi])
    self.treeview.insert('/'.join(cats),'end',v.name,text=v.name)
    self.controller.namemap[v.name] = v.qualname

  def tree_populate(self) -> None:
    done = []
    for v in self.controller.candict.values():
      if isinstance(v, ODVariable): self.tree_insert(v, done)
      elif isinstance(v, ODRecord):
        for vsub in v.values():
          assert isinstance(vsub, ODVariable)
          self.tree_insert(vsub, done)

  def tree_select(self, event) -> None:
    item = self.treeview.identify('item',event.x,event.y)
    iname = self.treeview.item(item,'text')
    idata = self.controller.get_var(iname)
    if not idata: return
    ta = f"{idata.description}\n{iname}\n{idata.index:#06X} - {idata.subindex:#04X}\n\n"
    if idata.min != None and idata.max != None and idata.factor != 1.0:
      tb = f"{idata.min*idata.factor} - {idata.max*idata.factor} {idata.unit}\n"
    elif idata.unit: tb=f"{idata.unit}\n"
    else: tb = ""
    tc = f"{idata.min} - {idata.max}"
    self.info_var.set(ta+tb+tc)
    sdata = self.controller.get_sdo_var(iname)
    if not sdata: return
    self.selection = iname
    try: self.out_var.set(f"Read from controller:   {sdata.raw} (data) = {sdata.phys} {idata.unit} (actual)")
    except Exception as e: self.out_var.set(f"Failed to read: {e}")

  def validinput(self, i) -> bool:
    if i.isdigit() or not i: return True
    try: float(i)
    except: return False
    return True

  def get_scaled(self):
    ns = self.entry_var.get()
    if not ns or ns is None: return 0
    idata = self.controller.get_var(self.selection)
    if not idata: return
    return idata.encode_phys(float(ns))
  
  def entrychanged(self, *e) -> None:
    s = self.get_scaled()
    self.out_var.set(f"Set will write:   {self.entry_var.get()} (actual) = {s} (data)")
  
  def set_value(self) -> None:
    if not self.selection: return
    ns = self.entry_var.get()
    if not ns or ns is None: return
    sdata = self.controller.get_sdo_var(self.selection)
    if not sdata: return
    n = float(ns)
    try: sdata.phys = n
    except Exception as e:
      self.entry_var.set("")
      self.out_var.set(f"Failed to write: {e}")


GUI().run()
