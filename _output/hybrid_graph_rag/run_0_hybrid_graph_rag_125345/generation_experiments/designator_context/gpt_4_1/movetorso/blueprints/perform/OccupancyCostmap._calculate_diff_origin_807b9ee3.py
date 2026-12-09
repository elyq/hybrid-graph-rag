# Node: OccupancyCostmap._calculate_diff_origin
# ID: OccupancyCostmap._calculate_diff_origin_807b9ee3
# Score: 0.7713508169887844
# Source: framework

    def _calculate_diff_origin(self, height: int, width: int) -> Pose:
        actual_origin = [int(height / 2) * self.resolution, int(width / 2) * self.resolution, 0]
        origin = np.array(self.meta_origin) + np.array(actual_origin)
        return Pose(origin)