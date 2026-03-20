# Copyright 2024, Red Hat, Inc.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from ansible.module_utils.basic import AnsibleModule
try:
    from ansible.module_utils.ca_common import fatal
except ImportError:
    from module_utils.ca_common import fatal
import datetime
import json
import os


ANSIBLE_METADATA = {
    'metadata_version': '1.1',
    'status': ['preview'],
    'supported_by': 'community'
}

DOCUMENTATION = '''
---
module: radosgw_syncgroup

short_description: Manage RADOS Gateway multisite sync policy groups, flows and pipes

version_added: "2.10"

description:
    - Manage RADOS Gateway multisite sync policy group creation, deletion and updates.
    - Manage sync group data flow rules (symmetrical and directional).
    - Manage sync group pipe configurations for fine-grained bucket-level sync control.
options:
    cluster:
        description:
            - The ceph cluster name.
        required: false
        default: ceph
        type: str
    group_id:
        description:
            - The sync policy group identifier.
        required: true
        type: str
    state:
        description:
            - If 'present' is used, the module creates a sync group if it
              doesn't exist or updates it if it already exists.
            - If 'absent' is used, the module will delete the sync group.
            - If 'info' is used, the module will return the current sync
              policy (json formatted).
        required: false
        choices: ['present', 'absent', 'info']
        default: present
        type: str
    status:
        description:
            - The sync policy group status.
            - enabled means sync is allowed and active.
            - allowed means sync is permitted but not activated.
            - forbidden means sync is blocked.
        required: false
        choices: ['enabled', 'allowed', 'forbidden']
        default: allowed
        type: str
    bucket:
        description:
            - Apply the sync policy at bucket level instead of zonegroup level.
            - When set, the policy only applies to this specific bucket.
        required: false
        type: str
    flows:
        description:
            - List of data flow rules for the sync group.
            - Each flow is a dict with keys flow_id, flow_type, and either
              zones (for symmetrical) or source_zone and dest_zone (for directional).
        required: false
        type: list
        elements: dict
        default: []
    pipes:
        description:
            - List of pipe configurations for the sync group.
            - Each pipe is a dict with keys pipe_id, source_zones, dest_zones,
              and optional source_bucket, dest_bucket, prefix, tags_add,
              tags_rm, dest_owner, storage_class, mode, uid.
        required: false
        type: list
        elements: dict
        default: []

author:
    - Ceph Ansible Team
'''

EXAMPLES = '''
- name: create a sync policy group (sync blocked)
  radosgw_syncgroup:
    group_id: mygroup
    status: forbidden

- name: create a sync group with symmetrical flow and pipe
  radosgw_syncgroup:
    group_id: mygroup
    status: enabled
    flows:
      - flow_id: flow1
        flow_type: symmetrical
        zones:
          - us-east
          - us-west
    pipes:
      - pipe_id: pipe1
        source_zones: ['*']
        dest_zones: ['*']

- name: create a sync group with directional flow
  radosgw_syncgroup:
    group_id: mygroup
    status: allowed
    flows:
      - flow_id: flow-dir1
        flow_type: directional
        source_zone: us-east
        dest_zone: us-west

- name: create a bucket-level sync policy
  radosgw_syncgroup:
    group_id: bucket-sync
    status: enabled
    bucket: mybucket
    flows:
      - flow_id: flow1
        flow_type: symmetrical
        zones:
          - us-east
          - us-west
    pipes:
      - pipe_id: pipe1
        source_zones: ['*']
        source_bucket: '*'
        dest_zones: ['*']
        dest_bucket: '*'

- name: create a pipe with prefix and tag filters
  radosgw_syncgroup:
    group_id: filtered-sync
    status: allowed
    pipes:
      - pipe_id: pipe-filtered
        source_zones: ['*']
        dest_zones: ['*']
        prefix: logs/
        tags_add: department=finance,priority=high
        storage_class: COLD
        mode: user
        uid: sync-user

- name: get sync policy info
  radosgw_syncgroup:
    group_id: mygroup
    state: info

- name: remove a sync policy group
  radosgw_syncgroup:
    group_id: mygroup
    state: absent
'''

RETURN = '''#  '''


def container_exec(binary, container_image):
    '''
    Build the docker CLI to run a command inside a container
    '''

    container_binary = os.getenv('CEPH_CONTAINER_BINARY')

    command_exec = [container_binary,
                    'run',
                    '--rm',
                    '--net=host',
                    '-v', '/etc/ceph:/etc/ceph:z',
                    '-v', '/var/lib/ceph/:/var/lib/ceph/:z',
                    '-v', '/var/log/ceph/:/var/log/ceph/:z',
                    '--entrypoint=' + binary, container_image]
    return command_exec


def is_containerized():
    '''
    Check if we are running on a containerized cluster
    '''

    if 'CEPH_CONTAINER_IMAGE' in os.environ:
        container_image = os.getenv('CEPH_CONTAINER_IMAGE')
    else:
        container_image = None

    return container_image


def pre_generate_radosgw_cmd(container_image=None):
    '''
    Generate radosgw-admin prefix command
    '''
    if container_image:
        cmd = container_exec('radosgw-admin', container_image)
    else:
        cmd = ['radosgw-admin']

    return cmd


def generate_radosgw_cmd(cluster, args, container_image=None):
    '''
    Generate 'radosgw-admin' command line to execute
    '''

    cmd = pre_generate_radosgw_cmd(container_image=container_image)

    base_cmd = [
        '--cluster',
        cluster,
    ]

    cmd.extend(base_cmd + args)

    return cmd


def exec_commands(module, cmd):
    '''
    Execute command(s)
    '''

    rc, out, err = module.run_command(cmd)

    return rc, cmd, out, err


def get_sync_policy(module, container_image=None):
    '''
    Get the current sync policy
    '''

    cluster = module.params.get('cluster')
    bucket = module.params.get('bucket')

    args = ['sync', 'policy', 'get']

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def get_sync_group(module, container_image=None):
    '''
    Get a specific sync group
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    bucket = module.params.get('bucket')

    args = [
        'sync', 'group', 'get',
        '--group-id=' + group_id,
    ]

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def create_sync_group(module, container_image=None):
    '''
    Create a sync policy group
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    status = module.params.get('status')
    bucket = module.params.get('bucket')

    args = [
        'sync', 'group', 'create',
        '--group-id=' + group_id,
        '--status=' + status,
    ]

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def modify_sync_group(module, container_image=None):
    '''
    Modify a sync policy group
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    status = module.params.get('status')
    bucket = module.params.get('bucket')

    args = [
        'sync', 'group', 'modify',
        '--group-id=' + group_id,
        '--status=' + status,
    ]

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def remove_sync_group(module, container_image=None):
    '''
    Remove a sync policy group
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    bucket = module.params.get('bucket')

    args = [
        'sync', 'group', 'remove',
        '--group-id=' + group_id,
    ]

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def create_flow(module, flow, container_image=None):
    '''
    Create a sync group flow
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    bucket = module.params.get('bucket')

    flow_id = flow.get('flow_id')
    flow_type = flow.get('flow_type')

    args = [
        'sync', 'group', 'flow', 'create',
        '--group-id=' + group_id,
        '--flow-id=' + flow_id,
        '--flow-type=' + flow_type,
    ]

    if flow_type == 'symmetrical':
        zones = flow.get('zones', [])
        if zones:
            args.extend(['--zones=' + ','.join(zones)])
    elif flow_type == 'directional':
        source_zone = flow.get('source_zone')
        dest_zone = flow.get('dest_zone')
        if source_zone:
            args.extend(['--source-zone=' + source_zone])
        if dest_zone:
            args.extend(['--dest-zone=' + dest_zone])

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def remove_flow(module, flow, container_image=None):
    '''
    Remove a sync group flow
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    bucket = module.params.get('bucket')

    flow_id = flow.get('flow_id')
    flow_type = flow.get('flow_type')

    args = [
        'sync', 'group', 'flow', 'remove',
        '--group-id=' + group_id,
        '--flow-id=' + flow_id,
        '--flow-type=' + flow_type,
    ]

    if flow_type == 'symmetrical':
        zones = flow.get('zones', [])
        if zones:
            args.extend(['--zones=' + ','.join(zones)])
    elif flow_type == 'directional':
        source_zone = flow.get('source_zone')
        dest_zone = flow.get('dest_zone')
        if source_zone:
            args.extend(['--source-zone=' + source_zone])
        if dest_zone:
            args.extend(['--dest-zone=' + dest_zone])

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def create_pipe(module, pipe, container_image=None):
    '''
    Create a sync group pipe
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    bucket = module.params.get('bucket')

    pipe_id = pipe.get('pipe_id')
    source_zones = pipe.get('source_zones', [])
    dest_zones = pipe.get('dest_zones', [])
    source_bucket = pipe.get('source_bucket')
    source_bucket_id = pipe.get('source_bucket_id')
    dest_bucket = pipe.get('dest_bucket')
    dest_bucket_id = pipe.get('dest_bucket_id')
    prefix = pipe.get('prefix')
    prefix_rm = pipe.get('prefix_rm', False)
    tags_add = pipe.get('tags_add')
    tags_rm = pipe.get('tags_rm')
    dest_owner = pipe.get('dest_owner')
    storage_class = pipe.get('storage_class')
    mode = pipe.get('mode')
    uid = pipe.get('uid')

    args = [
        'sync', 'group', 'pipe', 'create',
        '--group-id=' + group_id,
        '--pipe-id=' + pipe_id,
    ]

    if source_zones:
        args.extend(['--source-zones=' + ','.join(source_zones)])

    if dest_zones:
        args.extend(['--dest-zones=' + ','.join(dest_zones)])

    if source_bucket:
        args.extend(['--source-bucket=' + source_bucket])

    if source_bucket_id:
        args.extend(['--source-bucket-id=' + source_bucket_id])

    if dest_bucket:
        args.extend(['--dest-bucket=' + dest_bucket])

    if dest_bucket_id:
        args.extend(['--dest-bucket-id=' + dest_bucket_id])

    if prefix:
        args.extend(['--prefix=' + prefix])

    if prefix_rm:
        args.append('--prefix-rm')

    if tags_add:
        args.extend(['--tags-add=' + tags_add])

    if tags_rm:
        args.extend(['--tags-rm=' + tags_rm])

    if dest_owner:
        args.extend(['--dest-owner=' + dest_owner])

    if storage_class:
        args.extend(['--storage-class=' + storage_class])

    if mode:
        args.extend(['--mode=' + mode])

    if uid:
        args.extend(['--uid=' + uid])

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def remove_pipe(module, pipe, container_image=None):
    '''
    Remove a sync group pipe
    '''

    cluster = module.params.get('cluster')
    group_id = module.params.get('group_id')
    bucket = module.params.get('bucket')

    pipe_id = pipe.get('pipe_id')
    source_zones = pipe.get('source_zones', [])
    dest_zones = pipe.get('dest_zones', [])
    source_bucket = pipe.get('source_bucket')
    dest_bucket = pipe.get('dest_bucket')

    args = [
        'sync', 'group', 'pipe', 'remove',
        '--group-id=' + group_id,
        '--pipe-id=' + pipe_id,
    ]

    if source_zones:
        args.extend(['--source-zones=' + ','.join(source_zones)])

    if dest_zones:
        args.extend(['--dest-zones=' + ','.join(dest_zones)])

    if source_bucket:
        args.extend(['--source-bucket=' + source_bucket])

    if dest_bucket:
        args.extend(['--dest-bucket=' + dest_bucket])

    if bucket:
        args.extend(['--bucket=' + bucket])

    cmd = generate_radosgw_cmd(cluster=cluster,
                               args=args,
                               container_image=container_image)

    return cmd


def _find_group_in_policy(policy, group_id):
    '''
    Find a group by id in the sync policy output.
    The policy output is a list of group objects.
    '''
    if isinstance(policy, list):
        for group in policy:
            if group.get('id') == group_id:
                return group
    elif isinstance(policy, dict):
        for group in policy.get('groups', []):
            if group.get('id') == group_id:
                return group
    return None


def _normalize_flow(flow):
    '''
    Normalize a flow definition for comparison
    '''
    return {
        'flow_id': flow.get('flow_id', flow.get('id', '')),
        'flow_type': flow.get('flow_type', flow.get('type', '')),
        'zones': sorted(flow.get('zones', [])),
        'source_zone': flow.get('source_zone', ''),
        'dest_zone': flow.get('dest_zone', ''),
    }


def _get_existing_flows(group):
    '''
    Extract existing flows from a group definition and normalize them
    '''
    flows = []
    data_flow = group.get('data_flow', {})

    for sym_flow in data_flow.get('symmetrical', []):
        zones = [z.get('name', z) if isinstance(z, dict) else z
                 for z in sym_flow.get('zones', [])]
        flows.append({
            'flow_id': sym_flow.get('id', ''),
            'flow_type': 'symmetrical',
            'zones': sorted(zones),
            'source_zone': '',
            'dest_zone': '',
        })

    for dir_flow in data_flow.get('directional', []):
        src = dir_flow.get('source_zone', '')
        dst = dir_flow.get('dest_zone', '')
        flows.append({
            'flow_id': dir_flow.get('id', ''),
            'flow_type': 'directional',
            'zones': [],
            'source_zone': src,
            'dest_zone': dst,
        })

    return flows


def _normalize_pipe(pipe):
    '''
    Normalize a pipe definition for comparison
    '''
    return {
        'pipe_id': pipe.get('pipe_id', pipe.get('id', '')),
        'source_zones': sorted(pipe.get('source_zones', [])),
        'dest_zones': sorted(pipe.get('dest_zones', [])),
        'source_bucket': pipe.get('source_bucket', ''),
        'dest_bucket': pipe.get('dest_bucket', ''),
        'prefix': pipe.get('prefix', ''),
        'tags_add': pipe.get('tags_add', ''),
        'tags_rm': pipe.get('tags_rm', ''),
        'dest_owner': pipe.get('dest_owner', ''),
        'storage_class': pipe.get('storage_class', ''),
        'mode': pipe.get('mode', ''),
        'uid': pipe.get('uid', ''),
    }


def _get_existing_pipes(group):
    '''
    Extract existing pipes from a group definition and normalize them
    '''
    pipes = []
    for pipe in group.get('pipes', []):
        source = pipe.get('source', {})
        dest = pipe.get('dest', {})
        source_zones = source.get('zones', [])
        if isinstance(source_zones, list):
            source_zones = [z.get('name', z) if isinstance(z, dict) else z for z in source_zones]
        dest_zones = dest.get('zones', [])
        if isinstance(dest_zones, list):
            dest_zones = [z.get('name', z) if isinstance(z, dict) else z for z in dest_zones]
        source_bucket = source.get('bucket', '')
        dest_bucket = dest.get('bucket', '')
        params = pipe.get('params', {})
        source_params = params.get('source', {})
        dest_params = params.get('dest', {})
        pipes.append({
            'pipe_id': pipe.get('id', ''),
            'source_zones': sorted(source_zones),
            'dest_zones': sorted(dest_zones),
            'source_bucket': source_bucket or '',
            'dest_bucket': dest_bucket or '',
            'prefix': source_params.get('prefix', ''),
            'tags_add': source_params.get('tags_add', ''),
            'tags_rm': source_params.get('tags_rm', ''),
            'dest_owner': dest_params.get('owner', ''),
            'storage_class': dest_params.get('storage_class', ''),
            'mode': params.get('mode', ''),
            'uid': params.get('user', ''),
        })
    return pipes


def exit_module(module, out, rc, cmd, err, startd, changed=False):
    endd = datetime.datetime.now()
    delta = endd - startd

    result = dict(
        cmd=cmd,
        start=str(startd),
        end=str(endd),
        delta=str(delta),
        rc=rc,
        stdout=out.rstrip("\r\n"),
        stderr=err.rstrip("\r\n"),
        changed=changed,
    )
    module.exit_json(**result)


def run_module():
    module_args = dict(
        cluster=dict(type='str', required=False, default='ceph'),
        group_id=dict(type='str', required=True),
        state=dict(type='str', required=False, choices=['present', 'absent', 'info'], default='present'),  # noqa: E501
        status=dict(type='str', required=False, choices=['enabled', 'allowed', 'forbidden'], default='allowed'),  # noqa: E501
        bucket=dict(type='str', required=False),
        flows=dict(type='list', required=False, default=[], elements='dict'),
        pipes=dict(type='list', required=False, default=[], elements='dict'),
    )

    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True,
    )

    # Gather module parameters in variables
    group_id = module.params.get('group_id')
    state = module.params.get('state')
    status = module.params.get('status')
    flows = module.params.get('flows')
    pipes = module.params.get('pipes')

    if module.check_mode:
        module.exit_json(
            changed=False,
            stdout='',
            stderr='',
            rc=0,
            start='',
            end='',
            delta='',
        )

    startd = datetime.datetime.now()
    changed = False

    # will return either the image name or None
    container_image = is_containerized()

    # Get current sync policy to check if group exists
    rc, cmd, out, err = exec_commands(module, get_sync_policy(module, container_image=container_image))  # noqa: E501

    existing_group = None
    if rc == 0:
        try:
            policy = json.loads(out)
            existing_group = _find_group_in_policy(policy, group_id)
        except (ValueError, KeyError):
            existing_group = None

    if state == "info":
        if existing_group:
            # Group exists - return the group
            out = json.dumps(existing_group, indent=2)
            rc = 0
            err = ''
        elif rc == 0:
            # Policy retrieved OK but group not found
            rc = 2  # ENOENT
            out = json.dumps(policy, indent=2)
            err = "sync group '{}' not found".format(group_id)
        exit_module(module=module, out=out, rc=rc, cmd=cmd,
                    err=err, startd=startd, changed=False)
        return

    if state == "present":
        if rc != 0:
            fatal("failed to get sync policy to check group '{}': {}".format(group_id, err), module)  # noqa: E501
        if existing_group:
            # Group exists - check if status needs updating
            current_status = existing_group.get('status', '')
            if current_status != status:
                rc, cmd, out, err = exec_commands(module, modify_sync_group(module, container_image=container_image))  # noqa: E501
                if rc != 0:
                    fatal("failed to modify sync group '{}': {}".format(group_id, err), module)  # noqa: E501
                changed = True
        else:
            # Group doesn't exist - create it
            rc, cmd, out, err = exec_commands(module, create_sync_group(module, container_image=container_image))  # noqa: E501
            if rc != 0:
                fatal("failed to create sync group '{}': {}".format(group_id, err), module)  # noqa: E501
            changed = True

        # Manage flows
        if flows:
            # Re-read the group to get current state after potential creation
            _rc, _cmd, _out, _err = exec_commands(module, get_sync_policy(module, container_image=container_image))  # noqa: E501
            current_group = None
            if _rc == 0:
                try:
                    current_policy = json.loads(_out)
                    current_group = _find_group_in_policy(current_policy, group_id)  # noqa: E501
                except (ValueError, KeyError):
                    pass

            existing_flows = _get_existing_flows(current_group) if current_group else []  # noqa: E501
            existing_flow_ids = [f['flow_id'] for f in existing_flows]

            for flow in flows:
                flow_id = flow.get('flow_id')
                if not flow_id:
                    fatal("flow_id is required for each flow entry", module)
                flow_type = flow.get('flow_type')
                if not flow_type:
                    fatal("flow_type is required for each flow entry", module)
                if flow_type not in ('symmetrical', 'directional'):
                    fatal("flow_type must be 'symmetrical' or 'directional'", module)  # noqa: E501

                desired = _normalize_flow(flow)
                needs_create = True

                if flow_id in existing_flow_ids:
                    # Check if existing flow matches desired state
                    for ef in existing_flows:
                        if ef['flow_id'] == flow_id:
                            if ef == desired:
                                needs_create = False
                            else:
                                # Remove old flow first, then recreate
                                rc, cmd, out, err = exec_commands(module, remove_flow(module, flow, container_image=container_image))  # noqa: E501
                                if rc != 0:
                                    fatal("failed to remove flow '{}': {}".format(flow_id, err), module)  # noqa: E501
                                changed = True
                            break

                if needs_create:
                    rc, cmd, out, err = exec_commands(module, create_flow(module, flow, container_image=container_image))  # noqa: E501
                    if rc != 0:
                        fatal("failed to create flow '{}': {}".format(flow_id, err), module)  # noqa: E501
                    changed = True

        # Manage pipes
        if pipes:
            # Re-read the group to get current state after flow changes
            _rc, _cmd, _out, _err = exec_commands(module, get_sync_policy(module, container_image=container_image))  # noqa: E501
            current_group = None
            if _rc == 0:
                try:
                    current_policy = json.loads(_out)
                    current_group = _find_group_in_policy(current_policy, group_id)  # noqa: E501
                except (ValueError, KeyError):
                    pass

            existing_pipes = _get_existing_pipes(current_group) if current_group else []  # noqa: E501
            existing_pipe_ids = [p['pipe_id'] for p in existing_pipes]

            for pipe in pipes:
                pipe_id = pipe.get('pipe_id')
                if not pipe_id:
                    fatal("pipe_id is required for each pipe entry", module)

                desired = _normalize_pipe(pipe)
                needs_create = True

                if pipe_id in existing_pipe_ids:
                    for ep in existing_pipes:
                        if ep['pipe_id'] == pipe_id:
                            if ep == desired:
                                needs_create = False
                            else:
                                # Remove old pipe first, then recreate
                                rc, cmd, out, err = exec_commands(module, remove_pipe(module, pipe, container_image=container_image))  # noqa: E501
                                if rc != 0:
                                    fatal("failed to remove pipe '{}': {}".format(pipe_id, err), module)  # noqa: E501
                                changed = True
                            break

                if needs_create:
                    rc, cmd, out, err = exec_commands(module, create_pipe(module, pipe, container_image=container_image))  # noqa: E501
                    if rc != 0:
                        fatal("failed to create pipe '{}': {}".format(pipe_id, err), module)  # noqa: E501
                    changed = True

    elif state == "absent":
        if rc != 0:
            fatal("failed to get sync policy to check group '{}': {}".format(group_id, err), module)  # noqa: E501
        if existing_group:
            rc, cmd, out, err = exec_commands(module, remove_sync_group(module, container_image=container_image))  # noqa: E501
            if rc != 0:
                fatal("failed to remove sync group '{}': {}".format(group_id, err), module)  # noqa: E501
            changed = True
        else:
            rc = 0
            out = "Sync group {} doesn't exist".format(group_id)

    exit_module(module=module, out=out, rc=rc, cmd=cmd,
                err=err, startd=startd, changed=changed)


def main():
    run_module()


if __name__ == '__main__':
    main()
