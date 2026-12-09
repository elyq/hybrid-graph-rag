# Node: ClosingMotion.__init__
# ID: ClosingMotion.__init___effdf033
# Score: 0.8520605619535253
# Source: framework

    def __init__(self, object_part: ObjectPart.Object, arm: str, resolver: Optional[Callable] = None):
        super().__init__(resolver)
        self.cmd: str = 'close'
        self.objet_part = object_part
        self.arm: str = arm