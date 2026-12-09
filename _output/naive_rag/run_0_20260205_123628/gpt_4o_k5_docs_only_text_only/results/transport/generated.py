class transportAction(ActionDesignatorDescription):
    """Description of the action to transport a box."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        box: ObjectDesignatorDescription
        target_location: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            ParkArmsActionDescription(Arms.BOTH).resolve().perform()
            MoveTorsoActionDescription([TorsoState.HIGH]).resolve().perform()

            pickup_arm = Arms.RIGHT
            pickup_pose = CostmapLocation(target=self.box, reachable_for=robot_desig, reachable_arm=pickup_arm)

            NavigateActionDescription(target_location=pickup_pose).resolve().perform()

            grasp_description = GraspDescription(ApproachDirection.FRONT, VerticalAlignment.NoAlignment, False)
            PickUpActionDescription(object_designator=self.box, arm=[pickup_arm],
                                    grasp_description=grasp_description).resolve().perform()

            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

            place_stand = CostmapLocation(self.target_location, reachable_for=robot_desig, reachable_arm=[pickup_arm],
                                          object_in_hand=self.box.resolve())

            NavigateActionDescription(target_location=place_stand).resolve().perform()

            PlaceActionDescription(self.box, target_location=self.target_location, arm=[pickup_arm]).resolve().perform()

            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMtransportAction:
            return ORMtransportAction(
                box=self.box,
                target_location=self.target_location,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # TODO: insert into DB through ORMClass
            pass

    def __init__(self, box: ObjectDesignatorDescription, target_location: ObjectDesignatorDescription, resolver=None):
        super(transportAction, self).__init__(resolver)
        self.box = box
        self.target_location = target_location

    def ground(self) -> Action:
        return self.Action(self.box.resolve(), self.target_location.resolve())

    def __iter__(self):
        yield self.box
        yield self.target_location