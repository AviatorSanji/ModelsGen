import json



def json_to_network_sql(sql_statements,json_data):
    """
    将JSON数据转换为SQL插入语句

    Args:
        json_data: 包含网络信息的JSON数据

    Returns:
        list: SQL插入语句列表
    """
    sql_statements = []

    # 检查JSON结构
    if 'body' in json_data and 'content' in json_data['body']:
        networks = json_data['body']['content']

        primary_id = 10000000000000000000000000000000
        belong_vpc_id = 10000000000000000000000000000000

        for network in networks:
            # 生成主键ID（使用雪花算法）
            primary_id = primary_id + 1

            # 构建VALUES部分
            values = [
                str(primary_id),  # id
                f"'{network['id']}'",  # network_id
                f"'{network['name']}'",  # dock_network_id
                f"'{network['routerId']}'",  # router_id
                f"'{network['name']}'",  # name
                '0',  # deleted
                f"'{network['createdTime']}'",  # created_time
                'NULL',  # created_by
                'NULL',  # created_name
                'NULL',  # updated_by
                f"'{network['createdTime']}'",  # updated_time（使用created_time）
                'NULL',  # updated_name
                str(belong_vpc_id)  # belong_vpc_id（固定值）
            ]

            # 构建完整的SQL语句
            sql = f"""INSERT INTO `rpmp_db`.`network_info` 
(`id`, `network_id`, `dock_network_id`, `router_id`, `name`, `deleted`, 
`created_time`, `created_by`, `created_name`, `updated_by`, `updated_time`, 
`updated_name`, `belong_vpc_id`) 
VALUES ({', '.join(values)});"""

            sql_statements.append(sql)

    return sql_statements


def convert_ip_version(ip_version):
    """将_ipVersion转换为数字类型"""
    if ip_version == "_4":
        return "4"
    elif ip_version == "_6":
        return "6"
    else:
        return ip_version.replace("_", "")  # 处理其他可能的情况


def json_to_subnet_sql(sql_statements,json_data):
    """
    将JSON数据转换为subnet_info表的SQL插入语句
    """
    # 检查JSON结构
    if 'body' in json_data and 'content' in json_data['body']:
        networks = json_data['body']['content']

        for network in networks:
            network_id = network['id']  # 网络ID，用于belong_network_id

            primary_id = 10000000000000000000000000000000

            # 遍历该网络下的所有子网
            for subnet in network.get('subnets', []):
                # 生成主键ID（使用雪花算法）
                primary_id = primary_id + 1
                # 生成唯一的subnet_uid
                subnet_uid = str("todo")

                # 构建VALUES部分
                values = [
                    str(primary_id),  # id
                    f"'{subnet_uid}'",  # subnet_uid
                    f"'{subnet['id']}'",  # subnet_id
                    f"'{subnet['name']}'",  # subnet_name
                    f"'{convert_ip_version(subnet['ipVersion'])}'",  # subnet_type
                    f"'{network_id}'",  # belong_network_id
                    '0',  # deleted
                    f"'{subnet['createdTime']}'",  # created_time
                    'NULL',  # created_by
                    'NULL',  # created_name
                    'NULL',  # updated_by
                    f"'{subnet['createdTime']}'",  # updated_time（使用created_time）
                    'NULL'  # updated_name
                ]

                # 构建完整的SQL语句
                sql = f"""INSERT INTO `rpmp_db`.`subnet_info` 
(`id`, `subnet_uid`, `subnet_id`, `subnet_name`, `subnet_type`, `belong_network_id`, `deleted`, 
`created_time`, `created_by`, `created_name`, `updated_by`, `updated_time`, `updated_name`) 
VALUES ({', '.join(values)});"""

                sql_statements.append(sql)

    return sql_statements


# 使用方法
if __name__ == "__main__":
    # 直接从您提供的JSON数据开始处理
    json_data = '''
    {
    "requestId": "reqId-5251f573e939840d95538-09c9e402-1",
    "errorMessage": null,
    "errorCode": null,
    "state": "OK",
    "body": {
        "total": 7,
        "content": [
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-7c011764712944cc858d9f757d7391e4",
                "createdTime": "2025-12-29 16:36:20",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-7c011764712944cc858d9f757d7391e4",
                        "createdTime": "2025-12-29 16:36:20",
                        "cidr": "2409:8080:5800:18f4::/64",
                        "gatewayIp": "2409:8080:5800:18f4::1",
                        "networkId": "5cbb97d1-1b2a-4811-8cb2-d4e37f408c97",
                        "id": "44b674f3-6bd6-4cf8-bdaf-b5637175eb38",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-7c011764712944cc858d9f757d7391e4",
                        "createdTime": "2025-12-29 16:36:20",
                        "cidr": "10.1.150.0/24",
                        "gatewayIp": "10.1.150.1",
                        "networkId": "5cbb97d1-1b2a-4811-8cb2-d4e37f408c97",
                        "id": "fde1c00d-8c3e-4c6b-9bcf-4056d8356152",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "5cbb97d1-1b2a-4811-8cb2-d4e37f408c97",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            },
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-5e18484120ec47b782cbb146915a05ed",
                "createdTime": "2025-12-29 16:33:38",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-5e18484120ec47b782cbb146915a05ed",
                        "createdTime": "2025-12-29 16:33:38",
                        "cidr": "2409:8080:5800:18f5::/64",
                        "gatewayIp": "2409:8080:5800:18f5::1",
                        "networkId": "81b814f6-cd53-4947-864e-44a6a50f3394",
                        "id": "3b6d48f7-847b-4cf7-99d4-d05bab2ce50d",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-5e18484120ec47b782cbb146915a05ed",
                        "createdTime": "2025-12-29 16:33:38",
                        "cidr": "10.1.151.0/24",
                        "gatewayIp": "10.1.151.1",
                        "networkId": "81b814f6-cd53-4947-864e-44a6a50f3394",
                        "id": "c984a1a6-0847-441d-8346-49af54a89089",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "81b814f6-cd53-4947-864e-44a6a50f3394",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            },
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-f56b2ce056bc46ffb6535a75a2d45993",
                "createdTime": "2025-12-29 16:31:37",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-f56b2ce056bc46ffb6535a75a2d45993",
                        "createdTime": "2025-12-29 16:31:37",
                        "cidr": "10.1.149.0/24",
                        "gatewayIp": "10.1.149.1",
                        "networkId": "e28c1021-eb3b-462d-a33f-4c8170d9f005",
                        "id": "9508437c-7a29-4d40-a394-031f9c64fe58",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-f56b2ce056bc46ffb6535a75a2d45993",
                        "createdTime": "2025-12-29 16:31:37",
                        "cidr": "2409:8080:5800:18f3::/64",
                        "gatewayIp": "2409:8080:5800:18f3::1",
                        "networkId": "e28c1021-eb3b-462d-a33f-4c8170d9f005",
                        "id": "e13ce47f-e762-403a-a9f0-c456358d73fb",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "e28c1021-eb3b-462d-a33f-4c8170d9f005",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            },
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-427de4b81b7a4d6f94a3522d484da8c3",
                "createdTime": "2025-12-29 16:30:20",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-427de4b81b7a4d6f94a3522d484da8c3",
                        "createdTime": "2025-12-29 16:30:20",
                        "cidr": "2409:8080:5800:18f2::/64",
                        "gatewayIp": "2409:8080:5800:18f2::1",
                        "networkId": "53709530-8808-4bab-9f02-bfff4663d94a",
                        "id": "2490786e-1d4d-4865-8c8d-5e71f42beb77",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-427de4b81b7a4d6f94a3522d484da8c3",
                        "createdTime": "2025-12-29 16:30:20",
                        "cidr": "10.1.148.0/24",
                        "gatewayIp": "10.1.148.1",
                        "networkId": "53709530-8808-4bab-9f02-bfff4663d94a",
                        "id": "3f804309-ebe2-4849-94eb-65f5759e2e24",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "53709530-8808-4bab-9f02-bfff4663d94a",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            },
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-4172e8406319489096fe02ca46d706ab",
                "createdTime": "2025-12-29 16:29:19",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-4172e8406319489096fe02ca46d706ab",
                        "createdTime": "2025-12-29 16:29:19",
                        "cidr": "2409:8080:5800:18f1::/64",
                        "gatewayIp": "2409:8080:5800:18f1::1",
                        "networkId": "6b79f5a4-182b-431d-8762-a619c1ecd02a",
                        "id": "a522a08e-9737-4990-b25e-fd752ce37b5b",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-4172e8406319489096fe02ca46d706ab",
                        "createdTime": "2025-12-29 16:29:19",
                        "cidr": "10.1.147.0/24",
                        "gatewayIp": "10.1.147.1",
                        "networkId": "6b79f5a4-182b-431d-8762-a619c1ecd02a",
                        "id": "e297a76b-08e4-4eee-9bf2-f607b63d4da1",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "6b79f5a4-182b-431d-8762-a619c1ecd02a",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            },
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-a2078ea727ed49029ae05681d2a5e848",
                "createdTime": "2025-12-29 16:27:37",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-a2078ea727ed49029ae05681d2a5e848",
                        "createdTime": "2025-12-29 16:27:37",
                        "cidr": "10.1.146.0/24",
                        "gatewayIp": "10.1.146.1",
                        "networkId": "6ebd714c-c0cc-4253-9359-24c1636cb8bf",
                        "id": "17a95771-6cc8-4e1c-98b4-3c41eef28539",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-a2078ea727ed49029ae05681d2a5e848",
                        "createdTime": "2025-12-29 16:27:37",
                        "cidr": "2409:8080:5800:18f0::/64",
                        "gatewayIp": "2409:8080:5800:18f0::1",
                        "networkId": "6ebd714c-c0cc-4253-9359-24c1636cb8bf",
                        "id": "73da3848-2e8e-413e-9845-c661aa22e4a4",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "6ebd714c-c0cc-4253-9359-24c1636cb8bf",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            },
            {
                "shared": false,
                "ecStatus": "ACTIVE",
                "orderSource": "OP",
                "routTableName": null,
                "enabled": true,
                "edge": false,
                "deleted": false,
                "routerId": "c5906cd4-1a22-4680-8cb2-d470b7943d1e",
                "name": "subnet-725b04fbc9c146cdb015ab1abc815f77",
                "createdTime": "2025-11-11 20:10:41",
                "subnets": [
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_6",
                        "name": "subnet-725b04fbc9c146cdb015ab1abc815f77",
                        "createdTime": "2025-11-11 20:10:43",
                        "cidr": "2409:8c85:5400:4951::/64",
                        "gatewayIp": "2409:8c85:5400:4951::1",
                        "networkId": "5794724a-6920-4b6a-8eac-68bc0121ae17",
                        "id": "1519b116-f5cd-4fad-b117-0404cba5ad8d",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    },
                    {
                        "edge": false,
                        "deleted": false,
                        "ipVersion": "_4",
                        "name": "subnet-725b04fbc9c146cdb015ab1abc815f77",
                        "createdTime": "2025-11-11 20:10:42",
                        "cidr": "192.168.90.0/24",
                        "gatewayIp": "192.168.90.1",
                        "networkId": "5794724a-6920-4b6a-8eac-68bc0121ae17",
                        "id": "eb84d9e7-2f8a-4b6d-bfc5-178f9f447d95",
                        "networkType": null,
                        "region": "N020-GD-GZNJ05"
                    }
                ],
                "id": "5794724a-6920-4b6a-8eac-68bc0121ae17",
                "routerTableId": null,
                "region": "N020-GD-GZNJ05",
                "networkTypeEnum": "VM"
            }
        ],
        "empty": false
    },
    "errorParams": null
}
    '''

    data = json.loads(json_data)
    # 直接处理内存中的JSON数据
    sql_statements = []

    sql_statements = json_to_network_sql(sql_statements,data)
    sql_statements = json_to_subnet_sql(sql_statements,data)

    print("🎯 生成的SQL插入语句:")
    print("=" * 80)
    for i, sql in enumerate(sql_statements, 1):
        print(sql)