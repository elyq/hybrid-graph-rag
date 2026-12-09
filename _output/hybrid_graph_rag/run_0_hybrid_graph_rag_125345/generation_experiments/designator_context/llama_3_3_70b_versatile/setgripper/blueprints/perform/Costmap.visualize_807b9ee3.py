# Node: Costmap.visualize
# ID: Costmap.visualize_807b9ee3
# Score: 0.7203825294449981
# Source: framework

    def visualize(self) -> None:
        if self.vis_ids != []:
            return

        # working on a copy of the costmap, since found rectangles are deleted
        map = np.copy(self.map)
        curr_width = 0
        curr_height = 0
        curr_pose = []
        boxes = []
        # Finding all rectangles in the costmap
        for i in range(0, map.shape[0]):
            for j in range(0, map.shape[1]):
                if map[i][j] > 0:
                    curr_width = self._find_consectuive_line((i, j), map)
                    curr_pose = (i, j)
                    curr_height = self._find_max_box_height((i, j), curr_width, map)
                    avg = np.average(map[i:i + curr_height, j:j + curr_width])
                    boxes.append([curr_pose, curr_height, curr_width, avg])
                    map[i:i + curr_height, j:j + curr_width] = 0
        cells = []
        # Creation of the visual shapes, for documentation of the visual shapes
        # please look here: https://docs.google.com/document/d/10sXEhzFRSnvFcl3XxNGhnD4N2SedqwdAvK3dsihxVUA/edit#heading=h.q1gn7v6o58bf
        for box in boxes:
            visual = p.createVisualShape(p.GEOM_BOX,
                                         halfExtents=[(box[1] * self.resolution) / 2, (box[2] * self.resolution) / 2,
                                                      0.001],
                                         rgbaColor=[1, 0, 0, 0.6],
                                         visualFramePosition=[(box[0][0] + box[1] / 2) * self.resolution,
                                                              (box[0][1] + box[2] / 2) * self.resolution, 0.])
            cells.append(visual)
        # Set to 127 for since this is the maximal amount of links in a multibody
        for cell_parts in self._chunks(cells, 127):
            # Dummy paramater since these are needed to spawn visual shapes as a
            # multibody.
            link_poses = [[0, 0, 0] for c in cell_parts]
            link_orientations = [[0, 0, 0, 1] for c in cell_parts]
            link_masses = [1.0 for c in cell_parts]
            link_parent = [0 for c in cell_parts]
            link_joints = [p.JOINT_FIXED for c in cell_parts]
            link_collision = [-1 for c in cell_parts]
            link_joint_axis = [[1, 0, 0] for c in cell_parts]
            # The position at which the multibody will be spawned. Offset such that
            # the origin referes to the centre of the costmap.
            # origin_pose = self.origin.position_as_list()
            # base_pose = [origin_pose[0] - self.height / 2 * self.resolution,
            #              origin_pose[1] - self.width / 2 * self.resolution, origin_pose[2]]

            offset = [[-self.height / 2 * self.resolution, -self.width / 2 * self.resolution, 0.05], [0, 0, 0, 1]]
            new_pose = p.multiplyTransforms(self.origin.position_as_list(), self.origin.orientation_as_list(),
                                            offset[0], offset[1])

            map_obj = p.createMultiBody(baseVisualShapeIndex=-1, linkVisualShapeIndices=cell_parts,
                                        basePosition=new_pose[0], baseOrientation=new_pose[1], linkPositions=link_poses,
                                        # [0, 0, 1, 0]
                                        linkMasses=link_masses, linkOrientations=link_orientations,
                                        linkInertialFramePositions=link_poses,
                                        linkInertialFrameOrientations=link_orientations, linkParentIndices=link_parent,
                                        linkJointTypes=link_joints, linkJointAxis=link_joint_axis,
                                        linkCollisionShapeIndices=link_collision)
            self.vis_ids.append(map_obj)