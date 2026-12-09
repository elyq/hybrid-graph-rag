# Node: Costmap.__add__
# ID: Costmap.__add___807b9ee3
# Score: 0.795710022460185
# Source: framework

    def __add__(self, other: Costmap) -> Costmap:
        if isinstance(other, Costmap):
            return self.merge(other)
        else:
            raise ValueError(f"Can only combine two costmaps other type was {type(other)}")