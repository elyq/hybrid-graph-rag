# Node: DatabaseCostmapLocation.__iter__
# ID: DatabaseCostmapLocation.__iter___75bfa807
# Score: 0.7507217534050792
# Source: framework

    def __iter__(self) -> JPTCostmapLocation.Location:
        query = self.create_query_from_occupancy_costmap().limit(200)
        samples = query.all()
        for sample in samples:
            yield self.sample_to_location(sample)