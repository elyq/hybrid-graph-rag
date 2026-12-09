# Node: Transform.inverse_times
# ID: Transform.inverse_times_2b9acc80
# Score: 0.7823476844573516
# Source: framework

    def inverse_times(self, other_transform: Transform) -> Transform:
        inv = other_transform.invert()
        return self * inv