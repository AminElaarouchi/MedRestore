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

    var data = {"OkPercent": 12.368972746331236, "KoPercent": 87.63102725366876};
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
    createTable($("#apdexTable"), {"supportsControllersDiscrimination": true, "overall": {"data": [0.12316561844863731, 500, 1500, "Total"], "isController": false}, "titles": ["Apdex", "T (Toleration threshold)", "F (Frustration threshold)", "Label"], "items": [{"data": [0.0, 500, 1500, "API 02 - POST /api/data/import (Noisy PNG)"], "isController": false}, {"data": [0.0, 500, 1500, "API 05 - POST /api/predictions (DnCNN)"], "isController": false}, {"data": [0.0, 500, 1500, "Keycloak 03 - POST Token Exchange"], "isController": false}, {"data": [0.0, 500, 1500, "Keycloak 02 - POST Credentials"], "isController": false}, {"data": [1.0, 500, 1500, "Public 01 - GET / (Frontend)"], "isController": false}, {"data": [0.0, 500, 1500, "API 03 - GET /api/images/{id}"], "isController": false}, {"data": [0.0, 500, 1500, "API 01 - GET /api/models"], "isController": false}, {"data": [0.0, 500, 1500, "API 12 - GET /api/predictions?limit=20"], "isController": false}, {"data": [0.0, 500, 1500, "API 13 - GET /api/observations?limit=20"], "isController": false}, {"data": [0.0, 500, 1500, "API 06 - GET /api/predictions/{id}"], "isController": false}, {"data": [0.95, 500, 1500, "Keycloak 01 - GET OIDC Authorize (PKCE S256)"], "isController": false}, {"data": [0.0, 500, 1500, "API 04 - GET /api/images/{id}/content"], "isController": false}]}, function(index, item){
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
    createTable($("#statisticsTable"), {"supportsControllersDiscrimination": true, "overall": {"data": ["Total", 954, 836, 87.63102725366876, 6.71907756813416, 1, 552, 4.0, 7.0, 12.0, 52.0, 16.758304495230732, 11.451103222109017, 29.327976372152055], "isController": false}, "titles": ["Label", "#Samples", "FAIL", "Error %", "Average", "Min", "Max", "Median", "90th pct", "95th pct", "99th pct", "Transactions/s", "Received", "Sent"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 106, 106, 100.0, 5.698113207547172, 3, 25, 5.0, 8.299999999999997, 10.299999999999983, 24.369999999999933, 1.9973243390929134, 1.1781092781368356, 28.012573221486313], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 99, 99, 100.0, 5.4040404040404075, 2, 38, 4.0, 9.0, 17.0, 38.0, 1.9612115929396383, 1.1568084005229897, 0.7163018903900632], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 10, 10, 100.0, 10.2, 7, 16, 10.5, 15.700000000000001, 16.0, 16.0, 0.6523582751647204, 0.27011709831039205, 0.2949627748059234], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 10, 10, 100.0, 29.000000000000007, 9, 93, 22.5, 87.20000000000002, 93.0, 93.0, 0.64246707356248, 0.3682892306456794, 0.3438202698361709], "isController": false}, {"data": ["Public 01 - GET / (Frontend)", 108, 0, 0.0, 2.3981481481481497, 1, 43, 2.0, 3.0, 4.0, 40.56999999999991, 1.993723463171497, 1.4758226416835887, 0.2784203664389884], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 104, 104, 100.0, 4.663461538461538, 2, 51, 4.0, 6.0, 7.0, 49.10000000000011, 1.9718256451093037, 1.1630690328574407, 0.3774197523842026], "isController": false}, {"data": ["API 01 - GET /api/models", 108, 108, 100.0, 5.324074074074075, 3, 52, 4.0, 7.0, 12.0, 50.289999999999935, 2.0055710306406684, 1.1829735376044568, 0.36429317548746515], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 99, 99, 100.0, 4.252525252525254, 2, 20, 4.0, 6.0, 6.0, 20.0, 1.962338949454906, 1.1574733647175421, 0.38326932606541125], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 99, 99, 100.0, 4.292929292929293, 2, 12, 4.0, 6.0, 7.0, 12.0, 2.0016174686615447, 1.180641553780833, 0.3928956164071977], "isController": false}, {"data": ["API 06 - GET /api/predictions/{id}", 99, 99, 100.0, 4.919191919191919, 2, 21, 4.0, 7.0, 10.0, 21.0, 1.9366197183098592, 1.142303036971831, 0.38013726892605637], "isController": false}, {"data": ["Keycloak 01 - GET OIDC Authorize (PKCE S256)", 10, 0, 0.0, 178.59999999999997, 48, 552, 58.0, 541.6, 552.0, 552.0, 0.6066488716330988, 4.89845266622179, 0.2269008963237078], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 102, 102, 100.0, 4.323529411764707, 2, 25, 4.0, 6.0, 7.0, 24.48999999999998, 1.9502122289778594, 1.1503204944361591, 0.38851884249168295], "isController": false}]}, function(index, item){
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
    createTable($("#errorsTable"), {"supportsControllersDiscrimination": false, "titles": ["Type of error", "Number of errors", "% in errors", "% in all samples"], "items": [{"data": ["400/Bad Request", 20, 2.3923444976076556, 2.0964360587002098], "isController": false}, {"data": ["401", 816, 97.60765550239235, 85.53459119496856], "isController": false}]}, function(index, item){
        switch(index){
            case 2:
            case 3:
                item = item.toFixed(2) + '%';
                break;
        }
        return item;
    }, [[1, 1]]);

        // Create top5 errors by sampler
    createTable($("#top5ErrorsBySamplerTable"), {"supportsControllersDiscrimination": false, "overall": {"data": ["Total", 954, 836, "401", 816, "400/Bad Request", 20, "", "", "", "", "", ""], "isController": false}, "titles": ["Sample", "#Samples", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 106, 106, "401", 106, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 99, 99, "401", 99, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 10, 10, "400/Bad Request", 10, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 10, 10, "400/Bad Request", 10, "", "", "", "", "", "", "", ""], "isController": false}, {"data": [], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 104, 104, "401", 104, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 01 - GET /api/models", 108, 108, "401", 108, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 99, 99, "401", 99, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 99, 99, "401", 99, "", "", "", "", "", "", "", ""], "isController": false}, {"data": ["API 06 - GET /api/predictions/{id}", 99, 99, "401", 99, "", "", "", "", "", "", "", ""], "isController": false}, {"data": [], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 102, 102, "401", 102, "", "", "", "", "", "", "", ""], "isController": false}]}, function(index, item){
        return item;
    }, [[0, 0]], 0);

});
