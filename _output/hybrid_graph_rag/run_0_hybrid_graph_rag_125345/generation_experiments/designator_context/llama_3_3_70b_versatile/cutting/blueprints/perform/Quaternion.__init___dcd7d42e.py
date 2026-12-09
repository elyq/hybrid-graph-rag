# Node: Quaternion.__init__
# ID: Quaternion.__init___dcd7d42e
# Score: 0.8451677730964635
# Source: framework

    def __init__(self, x: float, y: float, z: float, w: float,  metadata_id: Optional[int] = None):
        super().__init__()
        self.x = x
        self.y = y
        self.z = z
        self.w = w
        self.metadata_id = metadata_id