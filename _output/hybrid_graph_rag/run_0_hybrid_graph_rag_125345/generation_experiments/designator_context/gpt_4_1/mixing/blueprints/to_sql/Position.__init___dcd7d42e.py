# Node: Position.__init__
# ID: Position.__init___dcd7d42e
# Score: 0.6853743329935791
# Source: framework

    def __init__(self, x: int, y: int, z: int, metadata_id: Optional[int] = None):
        super().__init__()
        self.x = x
        self.y = y
        self.z = z
        self.metadata_id = metadata_id