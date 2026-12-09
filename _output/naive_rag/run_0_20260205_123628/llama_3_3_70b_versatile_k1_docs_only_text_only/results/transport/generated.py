class transportAction(ActionDesignatorDescription):
    """Description of the transport action."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        box_designator: ObjectDesignatorDescription
        target_location: SemanticCostmapLocation

        @with_tree
        def perform(self) -> Any:
            ParkArmsActionDescription(Arms.BOTH).resolve().perform()

            MoveTorsoActionDescription([TorsoState.HIGH]).resolve().perform()

            pickup_arm = Arms.RIGHT
            pickup_pose = CostmapLocation(target=self.box_designator, reachable_for=robot_desig, reachable_arm=pickup_arm)

            NavigateActionDescription(target_location=pickup_pose).resolve().perform()

            grasp_description = GraspDescription(ApproachDirection.FRONT, VerticalAlignment.NoAlignment, False)
            PickUpActionDescription(object_designator=self.box_designator, arm=[pickup_arm],
                                    grasp_description=grasp_description).resolve().perform()

            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

            place_stand = CostmapLocation(self.target_location, reachable_for=robot_desig, reachable_arm=[pickup_arm],
                                          object_in_hand=self.box_designator.resolve())

            NavigateActionDescription(target_location=place_stand).resolve().perform()

            PlaceActionDescription(self.box_designator, target_location=self.target_location, arm=[pickup_arm]).resolve().perform()

            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMtransportAction:
            return ORMtransportAction(
                box_name=self.box_designator.resolve().name,
                target_location=self.target_location.resolve().name,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            return session.add(ORMtransportAction(
                box_name=self.box_designator.resolve().name,
                target_location=self.target_location.resolve().name,
            ))

    def __init__(self, box_description: ObjectDesignatorDescription, target_location: SemanticCostmapLocation, resolver=None):
        super(transportAction, self).__init__(resolver)
        self.box_description = box_description
        self.target_location = target_location

    def ground(self) -> Action:
        return self.Action(self.box_description, self.target_location)

    def __iter__(self):
        yield self.box_description
        yield self.target_location