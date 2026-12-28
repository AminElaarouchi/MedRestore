/*
   Licensed to the Apache Software Foundation (ASF) under one or more
   contributor license agreements.  See the NOTICE file distributed with
   this work for additional information regarding copyright ownership.
   The ASF licenses this file to You under the Apache License, Version 2.0
   (the "License"); you may not use this file except in compliance with
   the License.  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.
*/
var showControllersOnly = false;
var seriesFilter = "";
var filtersOnlySampleSeries = true;

/*
 * Add header in statistics table to group metrics by category
 * format
 *
 */
function summaryTableHeader(header) {
    var newRow = header.insertRow(-1);
    newRow.className = "tablesorter-no-sort";
    var cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Requests";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 3;
    cell.innerHTML = "Executions";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 7;
    cell.innerHTML = "Response Times (ms)";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 1;
    cell.innerHTML = "Throughput";
    newRow.appendChild(cell);

    cell = document.createElement('th');
    cell.setAttribute("data-sorter", false);
    cell.colSpan = 2;
    cell.innerHTML = "Network (KB/sec)";
    newRow.appendChild(cell);
}

/*
 * Populates the table identified by id parameter with the specified data and
 * format
 *
 */
function createTable(table, info, formatter, defaultSorts, seriesIndex, headerCreator) {
    var tableRef = table[0];

    // Create header and populate it with data.titles array
    var header = tableRef.createTHead();

    // Call callback is available
    if(headerCreator) {
        headerCreator(header);
    }

    var newRow = header.insertRow(-1);
    for (var index = 0; index < info.titles.length; index++) {
        var cell = document.createElement('th');
        cell.innerHTML = info.titles[index];
        newRow.appendChild(cell);
    }

    var tBody;

    // Create overall body if defined
    if(info.overall){
        tBody = document.createElement('tbody');
        tBody.className = "tablesorter-no-sort";
        tableRef.appendChild(tBody);
        var newRow = tBody.insertRow(-1);
        var data = info.overall.data;
        for(var index=0;index < data.length; index++){
            var cell = newRow.insertCell(-1);
            cell.innerHTML = formatter ? formatter(index, data[index]): data[index];
        }
    }

    // Create regular body
    tBody = document.createElement('tbody');
    tableRef.appendChild(tBody);

    var regexp;
    if(seriesFilter) {
        regexp = new RegExp(seriesFilter, 'i');
    }
    // Populate body with data.items array
    for(var index=0; index < info.items.length; index++){
        var item = info.items[index];
        if((!regexp || filtersOnlySampleSeries && !info.supportsControllersDiscrimination || regexp.test(item.data[seriesIndex]))
                &&
                (!showControllersOnly || !info.supportsControllersDiscrimination || item.isController)){
            if(item.data.length > 0) {
                var newRow = tBody.insertRow(-1);
                for(var col=0; col < item.data.length; col++){
                    var cell = newRow.insertCell(-1);
                    cell.innerHTML = formatter ? formatter(col, item.data[col]) : item.data[col];
                }
            }
        }
    }

    // Add support of columns sort
    table.tablesorter({sortList : defaultSorts});
}

$(document).ready(function() {

    // Customize table sorter default options
    $.extend( $.tablesorter.defaults, {
        theme: 'blue',
        cssInfoBlock: "tablesorter-no-sort",
        widthFixed: true,
        widgets: ['zebra']
    });

    var data = {"OkPercent": 100.0, "KoPercent": 0.0};
    var dataset = [
        {
            "label" : "FAIL",
            "data" : data.KoPercent,
            "color" : "#FF6347"
        },
        {
            "label" : "PASS",
            "data" : data.OkPercent,
            "color" : "#9ACD32"
        }];
    $.plot($("#flot-requests-summary"), dataset, {
        series : {
            pie : {
                show : true,
                radius : 1,
                label : {
                    show : true,
                    radius : 3 / 4,
                    formatter : function(label, series) {
                        return '<div style="font-size:8pt;text-align:center;padding:2px;color:white;">'
                            + label
                            + '<br/>'
                            + Math.round10(series.percent, -2)
                            + '%</div>';
                    },
                    background : {
                        opacity : 0.5,
                        color : '#000'
                    }
                }
            }
        },
        legend : {
            show : true
        }
    });

    // Creates APDEX table
    createTable($("#apdexTable"), {"supportsControllersDiscrimination": true, "overall": {"data": [0.9982876712328768, 500, 1500, "Total"], "isController": false}, "titles": ["Apdex", "T (Toleration threshold)", "F (Frustration threshold)", "Label"], "items": [{"data": [1.0, 500, 1500, "API 02 - POST /api/data/import (Noisy PNG)"], "isController": false}, {"data": [1.0, 500, 1500, "API 05 - POST /api/predictions (DnCNN)"], "isController": false}, {"data": [1.0, 500, 1500, "Keycloak 03 - POST Token Exchange"], "isController": false}, {"data": [1.0, 500, 1500, "Keycloak 02 - POST Credentials"], "isController": false}, {"data": [1.0, 500, 1500, "Public 01 - GET / (Frontend)"], "isController": false}, {"data": [1.0, 500, 1500, "API 03 - GET /api/images/{id}"], "isController": false}, {"data": [1.0, 500, 1500, "API 01 - GET /api/models"], "isController": false}, {"data": [1.0, 500, 1500, "API 12 - GET /api/predictions?limit=20"], "isController": false}, {"data": [0.9943820224719101, 500, 1500, "API 13 - GET /api/observations?limit=20"], "isController": false}, {"data": [1.0, 500, 1500, "API 06 - GET /api/predictions/{id}"], "isController": false}, {"data": [0.9, 500, 1500, "Keycloak 01 - GET OIDC Authorize (PKCE S256)"], "isController": false}, {"data": [1.0, 500, 1500, "API 04 - GET /api/images/{id}/content"], "isController": false}]}, function(index, item){
        switch(index){
            case 0:
                item = item.toFixed(3);
                break;
            case 1:
            case 2:
                item = formatDuration(item);
                break;
        }
        return item;
    }, [[0, 0]], 3);

    // Create statistics table
    createTable($("#statisticsTable"), {"supportsControllersDiscrimination": true, "overall": {"data": ["Total", 876, 0, 0.0, 60.1244292237443, 1, 503, 35.0, 142.30000000000007, 202.0, 380.9100000000003, 15.95047341587764, 73.12221540991442, 43.49728866988347], "isController": false}, "titles": ["Label", "#Samples", "FAIL", "Error %", "Average", "Min", "Max", "Median", "90th pct", "95th pct", "99th pct", "Transactions/s", "Received", "Sent"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 96, 0, 0.0, 92.93749999999996, 21, 482, 52.0, 224.6, 273.74999999999994, 482.0, 1.8465799799953835, 1.7221522274371008, 27.99286313668539], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 94, 0, 0.0, 92.09574468085106, 27, 367, 62.0, 193.5, 245.0, 367.0, 1.859030140020568, 1.815459121113836, 2.8393780654220393], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 10, 0, 0.0, 37.6, 15, 99, 32.5, 92.90000000000002, 99.0, 99.0, 0.7655209369976268, 2.6486725388501875, 0.4149063672203935], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 10, 0, 0.0, 90.6, 60, 120, 83.5, 119.6, 120.0, 120.0, 0.7621370322383965, 1.2131673462388537, 1.3307627086350124], "isController": false}, {"data": ["Public 01 - GET / (Frontend)", 97, 0, 0.0, 13.206185567010312, 1, 134, 4.0, 36.2, 51.799999999999955, 134.0, 1.8512863577372318, 1.3703857999656461, 0.25852924722307047], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 95, 0, 0.0, 48.04210526315789, 11, 469, 28.0, 95.4, 142.99999999999994, 469.0, 1.8725853504691319, 1.636683485029173, 2.532744834374754], "isController": false}, {"data": ["API 01 - GET /api/models", 96, 0, 0.0, 60.98958333333333, 13, 499, 31.0, 162.6, 212.45, 499.0, 1.8733534979022344, 2.2154600448824278, 2.466094253097863], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 91, 0, 0.0, 52.758241758241766, 11, 217, 33.0, 124.6, 164.59999999999974, 217.0, 1.8459541148548593, 23.196930087023553, 2.4552631879221862], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 89, 0, 0.0, 69.39325842696631, 12, 501, 43.0, 141.0, 251.5, 501.0, 1.8317279986828023, 17.934055380186464, 2.438130138871738], "isController": false}, {"data": ["API 06 - GET /api/predictions/{id}", 93, 0, 0.0, 47.68817204301076, 11, 209, 29.0, 103.20000000000002, 170.89999999999998, 209.0, 1.8475108268107594, 1.741625052147483, 2.5078516106122613], "isController": false}, {"data": ["Keycloak 01 - GET OIDC Authorize (PKCE S256)", 10, 0, 0.0, 174.1, 23, 503, 51.5, 502.8, 503.0, 503.0, 0.7221259387637204, 5.831307995739457, 0.2700920259243212], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 95, 0, 0.0, 52.15789473684212, 11, 301, 28.0, 136.20000000000002, 193.19999999999976, 301.0, 1.8655250962218206, 26.16289639339997, 2.5377699795283166], "isController": false}]}, function(index, item){
        switch(index){
            // Errors pct
            case 3:
                item = item.toFixed(2) + '%';
                break;
            // Mean
            case 4:
            // Mean
            case 7:
            // Median
            case 8:
            // Percentile 1
            case 9:
            // Percentile 2
            case 10:
            // Percentile 3
            case 11:
            // Throughput
            case 12:
            // Kbytes/s
            case 13:
            // Sent Kbytes/s
                item = item.toFixed(2);
                break;
        }
        return item;
    }, [[0, 0]], 0, summaryTableHeader);

    // Create error table
    createTable($("#errorsTable"), {"supportsControllersDiscrimination": false, "titles": ["Type of error", "Number of errors", "% in errors", "% in all samples"], "items": []}, function(index, item){
        switch(index){
            case 2:
            case 3:
                item = item.toFixed(2) + '%';
                break;
        }
        return item;
    }, [[1, 1]]);

        // Create top5 errors by sampler
    createTable($("#top5ErrorsBySamplerTable"), {"supportsControllersDiscrimination": false, "overall": {"data": ["Total", 876, 0, "", "", "", "", "", "", "", "", "", ""], "isController": false}, "titles": ["Sample", "#Samples", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors"], "items": [{"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}]}, function(index, item){
        return item;
    }, [[0, 0]], 0);

});
