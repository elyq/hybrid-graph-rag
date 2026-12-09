# Node: CostmapLocation.Location
# ID: CostmapLocation.Location_e20348e8
# Score: 0.6769376268923489
# Source: framework

    @dataclasses.dataclass
    class Location(LocationDesignatorDescription.Location):
        reachable_arms: List[str]
        """
        List of arms with which the pose can be reached, is only used when the 'rechable_for' parameter is used
        """