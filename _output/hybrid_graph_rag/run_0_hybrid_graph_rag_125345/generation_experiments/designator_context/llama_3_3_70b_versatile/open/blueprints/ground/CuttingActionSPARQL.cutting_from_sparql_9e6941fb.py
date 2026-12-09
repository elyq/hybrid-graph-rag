# Node: CuttingActionSPARQL.cutting_from_sparql
# ID: CuttingActionSPARQL.cutting_from_sparql_9e6941fb
# Score: 0.8884011507034302
# Source: framework

    def cutting_from_sparql(self) -> CuttingAction.Action:
        return self.Action(self.object_designator_description.ground(), self.arms[0], self.grasps[0])