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
    createTable($("#apdexTable"), {"supportsControllersDiscrimination": true, "overall": {"data": [0.9421286500211595, 500, 1500, "Total"], "isController": false}, "titles": ["Apdex", "T (Toleration threshold)", "F (Frustration threshold)", "Label"], "items": [{"data": [0.9133790737564322, 500, 1500, "API 02 - POST /api/data/import (Noisy PNG)"], "isController": false}, {"data": [0.9154545454545454, 500, 1500, "API 05 - POST /api/predictions (DnCNN)"], "isController": false}, {"data": [0.6863636363636364, 500, 1500, "Keycloak 03 - POST Token Exchange"], "isController": false}, {"data": [0.5954545454545455, 500, 1500, "Keycloak 02 - POST Credentials"], "isController": false}, {"data": [0.9850352112676056, 500, 1500, "API 03 - GET /api/images/{id}"], "isController": false}, {"data": [0.9691666666666666, 500, 1500, "API 01 - GET /api/models"], "isController": false}, {"data": [0.9726027397260274, 500, 1500, "API 12 - GET /api/predictions?limit=20"], "isController": false}, {"data": [0.9759519038076152, 500, 1500, "API 13 - GET /api/observations?limit=20"], "isController": false}, {"data": [0.9847908745247148, 500, 1500, "API 06 - GET /api/predictions/{id}"], "isController": false}, {"data": [0.7818181818181819, 500, 1500, "Keycloak 01 - GET OIDC Authorize (PKCE S256)"], "isController": false}, {"data": [0.9776386404293381, 500, 1500, "API 04 - GET /api/images/{id}/content"], "isController": false}]}, function(index, item){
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
    createTable($("#statisticsTable"), {"supportsControllersDiscrimination": true, "overall": {"data": ["Total", 4726, 0, 0.0, 236.38870080406255, 7, 10154, 91.0, 503.0, 698.0, 2545.7599999999948, 52.87299740445717, 250.18949140785824, 160.5121909926553], "isController": false}, "titles": ["Label", "#Samples", "FAIL", "Error %", "Average", "Min", "Max", "Median", "90th pct", "95th pct", "99th pct", "Transactions/s", "Received", "Sent"], "items": [{"data": ["API 02 - POST /api/data/import (Noisy PNG)", 583, 0, 0.0, 253.5523156089193, 13, 1480, 138.0, 662.0000000000002, 776.5999999999997, 1208.0799999999995, 6.688848095456631, 6.238067472894676, 101.39933249555416], "isController": false}, {"data": ["API 05 - POST /api/predictions (DnCNN)", 550, 0, 0.0, 242.68545454545455, 14, 1192, 138.0, 634.9000000000003, 807.6999999999996, 1035.4200000000005, 6.39319299306048, 6.243352532285625, 9.764603360494718], "isController": false}, {"data": ["Keycloak 03 - POST Token Exchange", 110, 0, 0.0, 1029.3090909090909, 14, 7214, 154.5, 3074.600000000003, 5691.949999999998, 7162.41, 1.3659166542492425, 4.726018267583073, 0.7403161553792281], "isController": false}, {"data": ["Keycloak 02 - POST Credentials", 110, 0, 0.0, 1919.681818181818, 74, 10154, 578.5, 6012.1, 8378.199999999997, 10106.92, 1.3887836780041916, 2.2106615186980783, 2.4248478650607277], "isController": false}, {"data": ["API 03 - GET /api/images/{id}", 568, 0, 0.0, 123.12323943661977, 7, 856, 70.0, 315.20000000000005, 400.8499999999997, 626.8599999999997, 6.551553110257563, 5.7261433858726365, 8.861231501666724], "isController": false}, {"data": ["API 01 - GET /api/models", 600, 0, 0.0, 151.135, 9, 1136, 78.5, 398.39999999999986, 539.9499999999999, 760.8300000000002, 6.852835360630461, 8.104280880589343, 9.021115298954943], "isController": false}, {"data": ["API 12 - GET /api/predictions?limit=20", 511, 0, 0.0, 147.12524461839524, 9, 968, 76.0, 395.40000000000003, 538.3999999999999, 764.9199999999998, 5.9880239520958085, 63.66946726654323, 7.964539670658683], "isController": false}, {"data": ["API 13 - GET /api/observations?limit=20", 499, 0, 0.0, 146.98396793587168, 9, 978, 81.0, 392.0, 494.0, 689.0, 5.877226043531518, 57.539986337510605, 7.822909274739707], "isController": false}, {"data": ["API 06 - GET /api/predictions/{id}", 526, 0, 0.0, 128.00190114068448, 8, 857, 68.0, 336.6, 449.89999999999986, 629.4100000000003, 6.142061443968285, 5.532147480995809, 8.337368561636637], "isController": false}, {"data": ["Keycloak 01 - GET OIDC Authorize (PKCE S256)", 110, 0, 0.0, 574.6727272727272, 28, 3587, 219.0, 1887.0000000000005, 2626.149999999999, 3558.73, 1.4512447722205364, 11.718981910563743, 0.5427995583598295], "isController": false}, {"data": ["API 04 - GET /api/images/{id}/content", 559, 0, 0.0, 128.44722719141333, 7, 1003, 63.0, 355.0, 483.0, 684.1999999999999, 6.461755424291114, 90.62233364086396, 8.790259087927268], "isController": false}]}, function(index, item){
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
    createTable($("#top5ErrorsBySamplerTable"), {"supportsControllersDiscrimination": false, "overall": {"data": ["Total", 4726, 0, "", "", "", "", "", "", "", "", "", ""], "isController": false}, "titles": ["Sample", "#Samples", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors", "Error", "#Errors"], "items": [{"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}, {"data": [], "isController": false}]}, function(index, item){
        return item;
    }, [[0, 0]], 0);

});
