# Node: TransportAction.ground
# ID: TransportAction.ground_d78b36ce
# Score: 1.0
# Source: sibling

    def ground(self) -> Action:
        obj_desig = (
            self.object_designator_description
            if isinstance(
                self.object_designator_description, ObjectDesignatorDescription.Object
            )
            else self.object_designator_description.resolve()
        )
        return self.Action(obj_desig, self.arms[0], self.target_locations[0])