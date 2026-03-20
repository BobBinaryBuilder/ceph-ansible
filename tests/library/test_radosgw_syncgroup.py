import os
import sys
from mock.mock import patch, MagicMock
import pytest
sys.path.append('./library')
import radosgw_syncgroup  # noqa: E402


fake_binary = 'radosgw-admin'
fake_cluster = 'ceph'
fake_container_binary = 'podman'
fake_container_image = 'docker.io/ceph/daemon:latest'
fake_container_cmd = [
    fake_container_binary,
    'run',
    '--rm',
    '--net=host',
    '-v', '/etc/ceph:/etc/ceph:z',
    '-v', '/var/lib/ceph/:/var/lib/ceph/:z',
    '-v', '/var/log/ceph/:/var/log/ceph/:z',
    '--entrypoint=' + fake_binary,
    fake_container_image
]
fake_group_id = 'mygroup'
fake_bucket = 'mybucket'
fake_sym_flow = {
    'flow_id': 'flow1',
    'flow_type': 'symmetrical',
    'zones': ['us-east', 'us-west'],
}
fake_dir_flow = {
    'flow_id': 'flow-dir1',
    'flow_type': 'directional',
    'source_zone': 'us-east',
    'dest_zone': 'us-west',
}
fake_pipe = {
    'pipe_id': 'pipe1',
    'source_zones': ['*'],
    'dest_zones': ['*'],
}
fake_pipe_full = {
    'pipe_id': 'pipe-full',
    'source_zones': ['zone1'],
    'dest_zones': ['zone2'],
    'source_bucket': 'src-bucket',
    'source_bucket_id': 'src-id',
    'dest_bucket': 'dst-bucket',
    'dest_bucket_id': 'dst-id',
    'prefix': 'logs/',
    'prefix_rm': False,
    'tags_add': 'dept=finance',
    'tags_rm': 'old-tag=val',
    'dest_owner': 'owner1',
    'storage_class': 'COLD',
    'mode': 'user',
    'uid': 'sync-user',
}
fake_params = {
    'cluster': fake_cluster,
    'group_id': fake_group_id,
    'state': 'present',
    'status': 'enabled',
    'bucket': None,
    'flows': [],
    'pipes': [],
}
fake_params_with_bucket = dict(fake_params, bucket=fake_bucket)


class TestRadosgwSyncgroupModule(object):

    @patch.dict(os.environ, {'CEPH_CONTAINER_BINARY': fake_container_binary})
    def test_container_exec(self):
        cmd = radosgw_syncgroup.container_exec(fake_binary, fake_container_image)
        assert cmd == fake_container_cmd

    def test_not_is_containerized(self):
        assert radosgw_syncgroup.is_containerized() is None

    @patch.dict(os.environ, {'CEPH_CONTAINER_IMAGE': fake_container_image})
    def test_is_containerized(self):
        assert radosgw_syncgroup.is_containerized() == fake_container_image

    @pytest.mark.parametrize('image', [None, fake_container_image])
    @patch.dict(os.environ, {'CEPH_CONTAINER_BINARY': fake_container_binary})
    def test_pre_generate_radosgw_cmd(self, image):
        if image:
            expected_cmd = fake_container_cmd
        else:
            expected_cmd = [fake_binary]

        assert radosgw_syncgroup.pre_generate_radosgw_cmd(image) == expected_cmd

    @pytest.mark.parametrize('image', [None, fake_container_image])
    @patch.dict(os.environ, {'CEPH_CONTAINER_BINARY': fake_container_binary})
    def test_generate_radosgw_cmd(self, image):
        if image:
            expected_cmd = list(fake_container_cmd)
        else:
            expected_cmd = [fake_binary]

        expected_cmd.extend([
            '--cluster',
            fake_cluster,
            'sync', 'policy', 'get',
        ])
        assert radosgw_syncgroup.generate_radosgw_cmd(fake_cluster, ['sync', 'policy', 'get'], image) == expected_cmd

    def test_get_sync_policy(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'policy', 'get',
        ]

        assert radosgw_syncgroup.get_sync_policy(fake_module) == expected_cmd

    def test_get_sync_policy_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'policy', 'get',
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.get_sync_policy(fake_module) == expected_cmd

    def test_get_sync_group(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'get',
            '--group-id=' + fake_group_id,
        ]

        assert radosgw_syncgroup.get_sync_group(fake_module) == expected_cmd

    def test_get_sync_group_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'get',
            '--group-id=' + fake_group_id,
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.get_sync_group(fake_module) == expected_cmd

    def test_create_sync_group(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'create',
            '--group-id=' + fake_group_id,
            '--status=enabled',
        ]

        assert radosgw_syncgroup.create_sync_group(fake_module) == expected_cmd

    def test_create_sync_group_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'create',
            '--group-id=' + fake_group_id,
            '--status=enabled',
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.create_sync_group(fake_module) == expected_cmd

    def test_modify_sync_group(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'modify',
            '--group-id=' + fake_group_id,
            '--status=enabled',
        ]

        assert radosgw_syncgroup.modify_sync_group(fake_module) == expected_cmd

    def test_modify_sync_group_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'modify',
            '--group-id=' + fake_group_id,
            '--status=enabled',
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.modify_sync_group(fake_module) == expected_cmd

    def test_remove_sync_group(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'remove',
            '--group-id=' + fake_group_id,
        ]

        assert radosgw_syncgroup.remove_sync_group(fake_module) == expected_cmd

    def test_remove_sync_group_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'remove',
            '--group-id=' + fake_group_id,
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.remove_sync_group(fake_module) == expected_cmd

    def test_create_flow_symmetrical(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'flow', 'create',
            '--group-id=' + fake_group_id,
            '--flow-id=flow1',
            '--flow-type=symmetrical',
            '--zones=us-east,us-west',
        ]

        assert radosgw_syncgroup.create_flow(fake_module, fake_sym_flow) == expected_cmd

    def test_create_flow_directional(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'flow', 'create',
            '--group-id=' + fake_group_id,
            '--flow-id=flow-dir1',
            '--flow-type=directional',
            '--source-zone=us-east',
            '--dest-zone=us-west',
        ]

        assert radosgw_syncgroup.create_flow(fake_module, fake_dir_flow) == expected_cmd

    def test_create_flow_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'flow', 'create',
            '--group-id=' + fake_group_id,
            '--flow-id=flow1',
            '--flow-type=symmetrical',
            '--zones=us-east,us-west',
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.create_flow(fake_module, fake_sym_flow) == expected_cmd

    def test_remove_flow_symmetrical(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'flow', 'remove',
            '--group-id=' + fake_group_id,
            '--flow-id=flow1',
            '--flow-type=symmetrical',
            '--zones=us-east,us-west',
        ]

        assert radosgw_syncgroup.remove_flow(fake_module, fake_sym_flow) == expected_cmd

    def test_remove_flow_directional(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'flow', 'remove',
            '--group-id=' + fake_group_id,
            '--flow-id=flow-dir1',
            '--flow-type=directional',
            '--source-zone=us-east',
            '--dest-zone=us-west',
        ]

        assert radosgw_syncgroup.remove_flow(fake_module, fake_dir_flow) == expected_cmd

    def test_create_pipe(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'pipe', 'create',
            '--group-id=' + fake_group_id,
            '--pipe-id=pipe1',
            '--source-zones=*',
            '--dest-zones=*',
        ]

        assert radosgw_syncgroup.create_pipe(fake_module, fake_pipe) == expected_cmd

    def test_create_pipe_full_options(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'pipe', 'create',
            '--group-id=' + fake_group_id,
            '--pipe-id=pipe-full',
            '--source-zones=zone1',
            '--dest-zones=zone2',
            '--source-bucket=src-bucket',
            '--source-bucket-id=src-id',
            '--dest-bucket=dst-bucket',
            '--dest-bucket-id=dst-id',
            '--prefix=logs/',
            '--tags-add=dept=finance',
            '--tags-rm=old-tag=val',
            '--dest-owner=owner1',
            '--storage-class=COLD',
            '--mode=user',
            '--uid=sync-user',
        ]

        assert radosgw_syncgroup.create_pipe(fake_module, fake_pipe_full) == expected_cmd

    def test_create_pipe_with_bucket(self):
        fake_module = MagicMock()
        fake_module.params = fake_params_with_bucket
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'pipe', 'create',
            '--group-id=' + fake_group_id,
            '--pipe-id=pipe1',
            '--source-zones=*',
            '--dest-zones=*',
            '--bucket=' + fake_bucket,
        ]

        assert radosgw_syncgroup.create_pipe(fake_module, fake_pipe) == expected_cmd

    def test_create_pipe_with_prefix_rm(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        pipe_with_prefix_rm = {
            'pipe_id': 'pipe-rm',
            'source_zones': ['*'],
            'dest_zones': ['*'],
            'prefix_rm': True,
        }
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'pipe', 'create',
            '--group-id=' + fake_group_id,
            '--pipe-id=pipe-rm',
            '--source-zones=*',
            '--dest-zones=*',
            '--prefix-rm',
        ]

        assert radosgw_syncgroup.create_pipe(fake_module, pipe_with_prefix_rm) == expected_cmd

    def test_remove_pipe(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'pipe', 'remove',
            '--group-id=' + fake_group_id,
            '--pipe-id=pipe1',
            '--source-zones=*',
            '--dest-zones=*',
        ]

        assert radosgw_syncgroup.remove_pipe(fake_module, fake_pipe) == expected_cmd

    def test_remove_pipe_with_buckets(self):
        fake_module = MagicMock()
        fake_module.params = fake_params
        pipe_with_buckets = {
            'pipe_id': 'pipe1',
            'source_zones': ['zone1'],
            'dest_zones': ['zone2'],
            'source_bucket': 'src-bucket',
            'dest_bucket': 'dst-bucket',
        }
        expected_cmd = [
            fake_binary,
            '--cluster', fake_cluster,
            'sync', 'group', 'pipe', 'remove',
            '--group-id=' + fake_group_id,
            '--pipe-id=pipe1',
            '--source-zones=zone1',
            '--dest-zones=zone2',
            '--source-bucket=src-bucket',
            '--dest-bucket=dst-bucket',
        ]

        assert radosgw_syncgroup.remove_pipe(fake_module, pipe_with_buckets) == expected_cmd

    def test_find_group_in_policy(self):
        policy = [
            {'id': 'group1', 'status': 'enabled'},
            {'id': 'group2', 'status': 'allowed'},
        ]
        result = radosgw_syncgroup._find_group_in_policy(policy, 'group2')
        assert result == {'id': 'group2', 'status': 'allowed'}

    def test_find_group_in_policy_not_found(self):
        policy = [
            {'id': 'group1', 'status': 'enabled'},
        ]
        result = radosgw_syncgroup._find_group_in_policy(policy, 'nonexistent')
        assert result is None

    def test_find_group_in_policy_empty(self):
        assert radosgw_syncgroup._find_group_in_policy([], 'group1') is None

    def test_find_group_in_policy_not_list(self):
        assert radosgw_syncgroup._find_group_in_policy({}, 'group1') is None

    def test_normalize_flow(self):
        flow = {
            'flow_id': 'flow1',
            'flow_type': 'symmetrical',
            'zones': ['us-west', 'us-east'],
        }
        result = radosgw_syncgroup._normalize_flow(flow)
        assert result == {
            'flow_id': 'flow1',
            'flow_type': 'symmetrical',
            'zones': ['us-east', 'us-west'],
            'source_zone': '',
            'dest_zone': '',
        }

    def test_normalize_flow_with_id_key(self):
        flow = {
            'id': 'flow1',
            'type': 'directional',
            'source_zone': 'zone1',
            'dest_zone': 'zone2',
        }
        result = radosgw_syncgroup._normalize_flow(flow)
        assert result == {
            'flow_id': 'flow1',
            'flow_type': 'directional',
            'zones': [],
            'source_zone': 'zone1',
            'dest_zone': 'zone2',
        }

    def test_get_existing_flows_symmetrical(self):
        group = {
            'data_flow': {
                'symmetrical': [
                    {'id': 'flow1', 'zones': [{'name': 'us-east'}, {'name': 'us-west'}]},
                ],
                'directional': [],
            }
        }
        result = radosgw_syncgroup._get_existing_flows(group)
        assert len(result) == 1
        assert result[0] == {
            'flow_id': 'flow1',
            'flow_type': 'symmetrical',
            'zones': ['us-east', 'us-west'],
            'source_zone': '',
            'dest_zone': '',
        }

    def test_get_existing_flows_directional(self):
        group = {
            'data_flow': {
                'symmetrical': [],
                'directional': [
                    {'id': 'flow-dir1', 'source_zone': 'us-east', 'dest_zone': 'us-west'},
                ],
            }
        }
        result = radosgw_syncgroup._get_existing_flows(group)
        assert len(result) == 1
        assert result[0] == {
            'flow_id': 'flow-dir1',
            'flow_type': 'directional',
            'zones': [],
            'source_zone': 'us-east',
            'dest_zone': 'us-west',
        }

    def test_get_existing_flows_mixed(self):
        group = {
            'data_flow': {
                'symmetrical': [
                    {'id': 'sym1', 'zones': ['zone1', 'zone2']},
                ],
                'directional': [
                    {'id': 'dir1', 'source_zone': 'zone1', 'dest_zone': 'zone2'},
                ],
            }
        }
        result = radosgw_syncgroup._get_existing_flows(group)
        assert len(result) == 2

    def test_get_existing_flows_empty(self):
        group = {'data_flow': {}}
        result = radosgw_syncgroup._get_existing_flows(group)
        assert result == []

    def test_get_existing_pipes(self):
        group = {
            'pipes': [
                {'id': 'pipe1'},
                {'id': 'pipe2'},
            ]
        }
        result = radosgw_syncgroup._get_existing_pipes(group)
        assert len(result) == 2
        assert result[0]['pipe_id'] == 'pipe1'
        assert result[1]['pipe_id'] == 'pipe2'

    def test_get_existing_pipes_with_details(self):
        group = {
            'pipes': [
                {
                    'id': 'pipe1',
                    'source': {
                        'zones': [{'name': 'zone1'}],
                        'bucket': 'src-bucket',
                    },
                    'dest': {
                        'zones': [{'name': 'zone2'}],
                        'bucket': 'dst-bucket',
                    },
                    'params': {
                        'source': {
                            'prefix': 'logs/',
                        },
                        'dest': {
                            'owner': 'owner1',
                            'storage_class': 'COLD',
                        },
                        'mode': 'user',
                        'user': 'sync-user',
                    },
                },
            ]
        }
        result = radosgw_syncgroup._get_existing_pipes(group)
        assert len(result) == 1
        assert result[0] == {
            'pipe_id': 'pipe1',
            'source_zones': ['zone1'],
            'dest_zones': ['zone2'],
            'source_bucket': 'src-bucket',
            'dest_bucket': 'dst-bucket',
            'prefix': 'logs/',
            'tags_add': '',
            'tags_rm': '',
            'dest_owner': 'owner1',
            'storage_class': 'COLD',
            'mode': 'user',
            'uid': 'sync-user',
        }

    def test_normalize_pipe(self):
        pipe = {
            'pipe_id': 'pipe1',
            'source_zones': ['zone2', 'zone1'],
            'dest_zones': ['*'],
            'source_bucket': 'src',
            'dest_bucket': 'dst',
        }
        result = radosgw_syncgroup._normalize_pipe(pipe)
        assert result == {
            'pipe_id': 'pipe1',
            'source_zones': ['zone1', 'zone2'],
            'dest_zones': ['*'],
            'source_bucket': 'src',
            'dest_bucket': 'dst',
            'prefix': '',
            'tags_add': '',
            'tags_rm': '',
            'dest_owner': '',
            'storage_class': '',
            'mode': '',
            'uid': '',
        }

    def test_get_existing_pipes_empty(self):
        group = {'pipes': []}
        result = radosgw_syncgroup._get_existing_pipes(group)
        assert result == []

    def test_get_existing_pipes_no_key(self):
        group = {}
        result = radosgw_syncgroup._get_existing_pipes(group)
        assert result == []
