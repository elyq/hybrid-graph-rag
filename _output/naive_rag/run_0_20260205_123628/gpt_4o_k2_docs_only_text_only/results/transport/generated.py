class transportAction(ActionDesignatorDescription):
    """Description of the action to transport a box."""

    @dataclasses.dataclass
    class Action(ActionDesignatorDescription.Action):
        box: ObjectDesignatorDescription
        destination: ObjectDesignatorDescription

        @with_tree
        def perform(self) -> Any:
            # Park the robot's arms
            ParkArmsActionDescription(Arms.BOTH).resolve().perform()

            # Move the robot's torso to a high position
            MoveTorsoActionDescription([TorsoState.HIGH]).resolve().perform()

            # Determine which arm to use for pickup
            pickup_arm = Arms.RIGHT
            pickup_pose = CostmapLocation(target=self.box, reachable_for=robot_desig, reachable_arm=pickup_arm)

            # Navigate to the box
            NavigateActionDescription(target_location=pickup_pose).resolve().perform()

            # Grasp the box
            grasp_description = GraspDescription(ApproachDirection.FRONT, VerticalAlignment.NoAlignment, False)
            PickUpActionDescription(object_designator=self.box, arm=[pickup_arm],
                                    grasp_description=grasp_description).resolve().perform()

            # Park the robot's arms
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

            # Determine the place location
            place_stand = CostmapLocation(self.destination, reachable_for=robot_desig, reachable_arm=[pickup_arm],
                                          object_in_hand=self.box.resolve())

            # Navigate to the destination
            NavigateActionDescription(target_location=place_stand).resolve().perform()

            # Place the box at the destination
            PlaceActionDescription(self.box, target_location=self.destination, arm=[pickup_arm]).resolve().perform()

            # Park the robot's arms
            ParkArmsActionDescription([Arms.BOTH]).resolve().perform()

        def to_sql(self) -> ORMtransportAction:
            return ORMtransportAction(
                box=self.box,
                destination=self.destination,
            )

        def insert(self, session: sqlalchemy.orm.session.Session, *args, **kwargs) -> Base:
            # Insert into DB through ORMClass
            pass

    def __init__(self, box_description: ObjectDesignatorDescription, destination_description: ObjectDesignatorDescription, resolver=None):
        super(transportAction, self).__init__(resolver)
        self.box_description = box_description
        self.destination_description = destination_description

    def ground(self) -> Action:
        return self.Action(self.box_description.resolve(), self.destination_description.resolve())

    def __iter__(self):
        yield self.box_description
        yield self.destination_description